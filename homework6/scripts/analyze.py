"""Сводка по пяти стабильным окнам. Никаких выдуманных серверных показателей."""
import argparse
import json
import math
from pathlib import Path
import statistics


def metric(summary, name, **tags):
    for key, value in summary.get('metrics', {}).items():
        base, _, suffix = key.partition('{')
        parsed = dict(item.split(':', 1) for item in suffix.rstrip('}').split(',') if item)
        if base == name and parsed == tags:
            return value.get('values', value)
    return {}


def read_lines(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]


def stats(records, key):
    values = [record[key] for record in records if valid_sample(record.get(key))]
    return {'avg': statistics.mean(values), 'max': max(values)} if values else {'avg': None, 'max': None}


def valid_sample(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def max_sample_gap(records):
    timestamps = sorted(record['epoch'] for record in records)
    return max((after - before for before, after in zip(timestamps, timestamps[1:])), default=0)


def analyze(summary, container_samples=(), generator_samples=()):
    profile = summary['profile']
    origin = metric(summary, 'load_origin_ms').get('value')
    if origin is None:
        raise ValueError('Load origin is missing: setup failed or no load requests completed')
    origin /= 1000
    rows = []
    for i, rate in enumerate(profile['rates']):
        tags = {'stage': f's{i + 1}', 'window': 'steady'}
        duration = metric(summary, 'load_duration', **tags)
        errors = metric(summary, 'load_http_failed', **tags).get('rate')
        checks = metric(summary, 'checks', phase='load', **tags).get('rate')
        count = metric(summary, 'load_requests', **tags).get('count', 0)
        start = origin + i * profile['stageSeconds'] + profile['settleSeconds']
        end = origin + (i + 1) * profile['stageSeconds']
        actual = count / profile['steadySeconds']
        target = rate * 1.2
        samples = [s for s in container_samples if start <= s['epoch'] < end
                   and valid_sample(s.get('cpu_percent')) and valid_sample(s.get('memory_bytes'))]
        generator = [s for s in generator_samples if start <= s['epoch'] < end]
        enough = count > 0 and all(duration.get(k) is not None for k in ('med', 'p(95)', 'p(99)'))
        slo = bool(enough and errors is not None and checks is not None and
                   duration['p(95)'] < 150 and duration['p(99)'] < 300 and errors < .01 and checks > .99)
        endpoint_values = {
            name: {**metric(summary, 'load_duration', endpoint=name, **tags),
                   'error_rate': metric(summary, 'load_http_failed', endpoint=name, **tags).get('rate'),
                   'check_rate': metric(summary, 'checks', phase='load', endpoint=name, **tags).get('rate')}
            for name in ('quotes', 'ratings_read', 'pizza', 'ratings_write')
        }
        rows.append({'stage': i + 1, 'target_iterations': rate, 'target_rps': target,
                     'actual_rps': actual, 'requests': count, 'med': duration.get('med'),
                     'p95': duration.get('p(95)'), 'p99': duration.get('p(99)'),
                     'errors': errors, 'checks': checks, 'slo': slo,
                     'delivered': actual >= target * .95,
                     'cpu': stats(samples, 'cpu_percent'), 'memory': stats(samples, 'memory_bytes'),
                     'server_samples': len(samples), 'docker_sample_gap_s': max_sample_gap(samples),
                     'generator_sample_gap_s': max_sample_gap(generator), 'generator_cpu': stats(generator, 'cpu_percent'),
                     'generator_rss': stats(generator, 'rss_bytes'), 'endpoints': endpoint_values})
    return {'origin_epoch': origin, 'profile': profile, 'rows': rows,
            'dropped_iterations': metric(summary, 'dropped_iterations').get('count', 0),
            'skipped_ratings': metric(summary, 'rating_write_skipped').get('count', 0)}


def number(value, suffix='', scale=1):
    return f'{value / scale:.2f}{suffix}' if value is not None else 'нет данных'


def render_report(analysis, metadata):
    rows = analysis['rows']
    limit = metadata.get('cpu_limit', .5)
    has_use = all(row['server_samples'] >= 3 for row in rows)
    valid_stand = bool(metadata.get('limits_verified')) and not analysis['profile']['verifyOnly'] and has_use
    valid = valid_stand and metadata.get('k6_exit') in (0, 99)
    best = max((row for row in rows if row['slo'] and row['delivered']),
               key=lambda row: row['actual_rps'], default=None)
    higher = [row for row in rows if best is None or row['stage'] > best['stage']]
    first_slo_failure = next((row for row in higher if not row['slo']), None)
    first_bad = first_slo_failure or next((row for row in higher if not row['delivered']), None)
    lines = ['# Инженерный отчёт: QuickPizza / k6', '',
             '**Статус:** ' + ('измерения выполнены на ограниченном Docker-стенде.' if valid else
                               'неполный/проверочный запуск; вывод о capacity на заданном стенде недопустим.'), '',
             '## Стенд', '',
             f"- ОС: {metadata.get('os', 'нет данных')}; CPU: {metadata.get('cpu_model', 'нет данных')}; "
             f"логических ядер: {metadata.get('logical_cpus', 'нет данных')}; RAM WSL/ОС: "
             f"{number(metadata.get('host_memory_bytes'), ' GiB', 1024**3)}.",
             f"- k6: {metadata.get('k6_version', 'нет данных')}; время: {metadata.get('started_at', 'нет данных')}.",
             f"- Образ: `{metadata.get('image', 'нет данных')}`; SQLite по умолчанию в памяти.",
             f"- Команда: `{metadata.get('docker_command', 'не выполнялась')}`.",
             f"- Лимиты: {limit} CPU / 512 MiB; проверка Docker inspect: {metadata.get('limits_verified', False)}; "
             f"OOMKilled: {metadata.get('oom_killed', 'нет данных')}.", '',
             '## Профиль нагрузки', '',
             '| Эндпоинт | Доля HTTP-запросов при успешном потоке | Проверки |',
             '|---|---:|---|',
             '| GET /api/quotes | 50% | 200; непустой quotes |',
             '| GET /api/ratings | 16,67% | 200; массив ratings и структура записей |',
             '| POST /api/pizza | 16,67% | 200; pizza.id и ингредиенты |',
             '| POST /api/ratings | 16,67% | 201; pizza_id и stars совпадают с запросом |', '',
             'Три scenarios: 60% итераций цитат, 20% чтения оценок, 20% «пицца + оценка». '
             'Итого 2 чтения на 1 запись. setup регистрирует одного пользователя и возвращает токен всем VU. '
             'Параметры: calories 400–1200, vegetarian true/false, max toppings 2–6, stars 1–5. '
             'Оценка использует ID из ответа генерации; все VU используют общую историю оценок.', '',
             '## Capacity по ступеням', '',
             f"Пять ступеней по {analysis['profile']['stageSeconds']} с; первые "
             f"{analysis['profile']['settleSeconds']} с каждой исключены из таблицы (переход/стабилизация). "
             'RPS и задержки сгруппированы по завершению запросов; мед/p95/p99 в мс. '
             'CPU — Docker % одного ядра, RAM — MiB; в ячейках среднее/максимум.', '',
             '| № | Target it/s → RPS | Actual RPS | med | p95 | p99 | Errors % | Checks % | CPU % avg/max | RAM MiB avg/max | Замеры CPU/RAM | SLO / подача ≥95% |',
             '|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|']
    for row in rows:
        lines.append(f"| {row['stage']} | {row['target_iterations']} → {row['target_rps']:.1f} | {row['actual_rps']:.1f} | "
                     f"{number(row['med'])} | {number(row['p95'])} | {number(row['p99'])} | "
                     f"{number(row['errors'], scale=.01)} | {number(row['checks'], scale=.01)} | "
                     f"{number(row['cpu']['avg'])}/{number(row['cpu']['max'])} | "
                     f"{number(row['memory']['avg'], scale=1024**2)}/{number(row['memory']['max'], scale=1024**2)} | "
                     f"{row['server_samples']} | {'PASS' if row['slo'] else 'FAIL'} / {'да' if row['delivered'] else 'нет'} |")
    lines += ['']
    if valid and best:
        lines += [f"**Наибольшая подтверждённая нагрузка в стабильном окне — {best['actual_rps']:.1f} RPS.** "
                  f"Ступень {best['stage']} с целью {best['target_rps']:.1f} RPS выполнила SLO и критерий подачи."]
        if first_slo_failure:
            lines += [f"На ступени {first_slo_failure['stage']} с целью {first_slo_failure['target_rps']:.1f} RPS "
                      f"фактически получено {first_slo_failure['actual_rps']:.1f} RPS с нарушением SLO. "
                      'Точный предел внутри измеренного диапазона остаётся неизвестным.']
        elif first_bad:
            lines += ['На более высоких целевых ступенях критерий подачи не выполнен. Верхняя граница по SLO остаётся неизвестной.']
        else:
            lines += ['На более высоких нагрузках для оценки верхней границы потребуется отдельный прогон.']
        earlier = [str(row['stage']) for row in rows if row['stage'] < best['stage']
                   and not (row['slo'] and row['delivered'])]
        if earlier:
            lines += [f"Результат относится к измеренному окну ступени {best['stage']}. "
                      f"Ступени {', '.join(earlier)} не выполнили все критерии, поэтому вся лестница остаётся частично подтверждённой."]
    elif valid:
        lines += ['**Максимальный RPS по заданию не подтверждён.** Ни одна ступень одновременно '
                  'не выполнила SLO и критерий подачи.']
    else:
        lines += ['**Максимальный RPS по заданию не подтверждён:** для вывода нужны проверенные лимиты '
                  'и минимум три полные пары CPU/RAM в стабильном окне каждой ступени.']
    lines += ['', '## Диагноз RED + USE', '',
              f"Dropped iterations: {analysis['dropped_iterations']}; пропуски зависимой записи оценки: "
              f"{analysis['skipped_ratings']}; код k6: {metadata.get('k6_exit', 'нет данных')}."]
    for row in rows:
        docker_gap = row.get('docker_sample_gap_s', 0)
        generator_gap = row.get('generator_sample_gap_s', 0)
        if row['slo'] and not row['delivered'] and docker_gap > 2 and generator_gap > 2:
            lines += [f"На ступени {row['stage']} с недоподачей в сырых данных есть интервалы между замерами "
                      f"до {docker_gap:.2f} с у Docker и до {generator_gap:.2f} с у генератора. "
                      'Причина этих пауз не установлена.']
    if first_bad:
        row = first_bad
        degraded = [k for k, v in row['endpoints'].items() if
                    (v.get('p(95)') is not None and v['p(95)'] >= 150) or
                    (v.get('p(99)') is not None and v['p(99)'] >= 300) or
                    (v.get('error_rate') is not None and v['error_rate'] >= .01) or
                    (v.get('check_rate') is not None and v['check_rate'] <= .99)]
        diagnosis = (f"Нарушения по эндпоинтам: {', '.join(degraded)}." if degraded else
                     'Постадийные данные не позволяют выделить эндпоинт с нарушением SLO.')
        lines += [f"Ступень {row['stage']} с нарушением {'SLO' if not row['slo'] else 'подачи'}. {diagnosis} "
                  'Эндпоинты (p95 / p99 мс; HTTP errors %; checks %): ' + '; '.join(
                      f"{name}={number(v.get('p(95)'))}/{number(v.get('p(99)'))}; "
                      f"{number(v.get('error_rate'), scale=.01)}; {number(v.get('check_rate'), scale=.01)}"
                      for name, v in row['endpoints'].items()) + '.']
        if row['cpu']['avg'] is not None and row['cpu']['avg'] >= limit * 100 * .9:
            lines += [f"CPU контейнера близок к квоте: {row['cpu']['avg']:.1f}% из доступных {limit * 100:.0f}%. "
                      'Это поддерживает гипотезу CPU bottleneck; для доказательства throttling нужны cgroup-счётчики.']
        if row['memory']['max'] is not None and row['memory']['max'] >= 512 * 1024**2 * .9:
            lines += ['RAM близка к лимиту. Проверьте OOMKilled и docker logs перед выводом о памяти.']
        lines += [f"Генератор на этой ступени: CPU max {number(row['generator_cpu']['max'], '%')}, "
                  f"RSS max {number(row['generator_rss']['max'], ' MiB', 1024**2)}. "
                  'CPU процесса может превышать 100% на нескольких ядрах.']
    lines += ['Если чтение/запись ratings деградируют раньше quotes при запасе CPU/RAM, SQLite — гипотеза, '
              'а не доказанный диагноз: нужны lock/SQL/профили. Общая история пользователя растёт, '
              'поэтому GET ratings со временем становится дороже. Dropped iterations сами по себе не доказывают '
              'ограничение генератора: VU могут исчерпаться из-за задержек сервера. '
              'docker stats показывает utilization; saturation и ошибки ресурса полностью не измерены.', '',
              'Файлы доказательств: summary.json, docker-stats.jsonl, generator.jsonl, metadata.json, '
              'k6.log, container.log в каталоге прогона; интерактивный HTML — capacity_report.html.', '']
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('run_directory', type=Path)
    parser.add_argument('--report', type=Path, default=Path('REPORT.md'))
    args = parser.parse_args()
    d = args.run_directory
    summary = json.loads((d / 'summary.json').read_text(encoding='utf-8'))
    metadata = json.loads((d / 'metadata.json').read_text(encoding='utf-8'))
    result = analyze(summary, read_lines(d / 'docker-stats.jsonl'), read_lines(d / 'generator.jsonl'))
    (d / 'analysis.json').write_text(json.dumps(result, indent=2))
    args.report.write_text(render_report(result, metadata), encoding='utf-8')


if __name__ == '__main__':
    main()
