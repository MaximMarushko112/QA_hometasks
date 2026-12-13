#!/usr/bin/env python3
"""Полный запуск на Windows или Linux: Docker, smoke, capacity, HTML и REPORT.md."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import shlex
import shutil
import subprocess
import sys
import time
import urllib.request

from analyze import analyze, read_lines, render_report
from monitor import Monitor

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_IMAGE = 'ghcr.io/grafana/quickpizza-local@sha256:9d6df3cbb94ea61ee79083fdcc047a77d7131d1142d5bd4c9fe943fbd57b588c'
MEMORY = 512 * 1024**2


def command(args):
    try:
        return subprocess.check_output(args, text=True, encoding='utf-8', errors='replace',
                                       stderr=subprocess.STDOUT).strip()
    except subprocess.CalledProcessError as error:
        detail = error.output.strip() or f'код выхода {error.returncode}'
        raise RuntimeError(f'{shlex.join(args)}: {detail}') from error


def inspect(container):
    return json.loads(command(['docker', 'inspect', container]))[0]


def host_information():
    info = {'os': f'{platform.system()} {platform.release()}', 'logical_cpus': os.cpu_count()}
    if os.name == 'nt':
        info['cpu_model'] = os.environ.get('PROCESSOR_IDENTIFIER', 'нет данных')
    try:
        info['cpu_model'] = next(line.split(':', 1)[1].strip() for line in Path('/proc/cpuinfo').read_text().splitlines()
                                 if line.startswith('model name'))
        info['host_memory_bytes'] = int(next(line.split()[1] for line in Path('/proc/meminfo').read_text().splitlines()
                                           if line.startswith('MemTotal:'))) * 1024
    except (OSError, StopIteration, ValueError):
        pass
    return info


def wait_ready():
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for _ in range(120):
        try:
            with opener.open('http://127.0.0.1:3333/api/quotes', timeout=1) as response:
                body = json.load(response)
            if isinstance(body.get('quotes'), list) and body['quotes']:
                return
        except Exception:
            pass
        time.sleep(.5)
    raise RuntimeError('QuickPizza not ready at localhost:3333; inspect container.log')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cpus', type=float, default=.5, choices=[.5, 1.0], help='1.0 — необязательное задание A')
    parser.add_argument('--rates', default='10,40,160,640,2560', help='пять кратных 5 значений итераций/с')
    parser.add_argument('--max-attempts', type=int, default=3, choices=[1, 2, 3])
    parser.add_argument('--image', default=DEFAULT_IMAGE)
    parser.add_argument('--container', default='quickpizza')
    args = parser.parse_args()
    try:
        rates = [int(value) for value in args.rates.split(',')]
    except ValueError:
        parser.error('--rates: перечислите пять целых значений через запятую')
    if len(rates) != 5 or any(value < 5 or value > 10000 or value % 5 for value in rates):
        parser.error('--rates: нужны пять положительных кратных 5, не более 10000')
    if not all(rates[i] < rates[i + 1] for i in range(4)):
        parser.error('--rates должны строго возрастать')
    for executable in ('docker', 'k6'):
        if not shutil.which(executable):
            raise RuntimeError(f'{executable} не найден в PATH; см. быстрый старт в README.md')
    engine_os = command(['docker', 'info', '--format', '{{.OSType}}'])
    if engine_os != 'linux':
        raise RuntimeError('Для образа QuickPizza нужен режим Linux containers в Docker Desktop')
    k6_version = command(['k6', 'version'])
    if subprocess.run(['docker', 'inspect', args.container], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
        raise RuntimeError(f'Контейнер {args.container} уже существует. Скрипт не останавливает чужой стенд; '
                           'используйте --container quickpizza-k6 или остановите свой контейнер вручную.')
    run_root = ROOT / 'results' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    run_root.mkdir(parents=True, exist_ok=False)
    env = {key: value for key, value in os.environ.items() if not key.upper().startswith('K6_')}
    env.update(BASE_URL='http://127.0.0.1:3333', NO_PROXY='localhost,127.0.0.1,::1',
               no_proxy='localhost,127.0.0.1,::1', K6_NO_USAGE_REPORT='true')
    # Не наследуем проверочный режим или укороченный профиль из предыдущей сессии.
    env.update(VERIFY_ONLY='0', STAGE_SECONDS='25', SETTLE_SECONDS='5')
    suffix = '' if args.cpus == .5 else '_1CPU'
    published_report = ROOT / f'REPORT{suffix}.md'
    published_dashboard = ROOT / f'capacity_report{suffix}.html'
    last_analysis = None
    last_directory = None
    for attempt in range(1, args.max_attempts + 1):
        container_id = None
        monitor = None
        process = None
        directory = run_root / f'attempt-{attempt:02d}'
        directory.mkdir()
        cidfile = directory / 'container.cid'
        k6_config = directory / 'k6-config.json'
        k6_config.write_text('{}\n', encoding='utf-8')
        metadata = {**host_information(), 'started_at': datetime.now(timezone.utc).isoformat(),
                    'k6_version': k6_version, 'cpu_limit': args.cpus, 'image': args.image,
                    'attempt': attempt, 'rates': rates}
        docker_run = ['docker', 'run', '-d', '--cidfile', str(cidfile), '--name', args.container, '--cpus', str(args.cpus),
                      '--memory', '512m', '--memory-swap', '512m', '-p', '127.0.0.1:3333:3333', args.image]
        metadata['docker_command'] = shlex.join(docker_run)
        print(f'Попытка {attempt}: запуск QuickPizza, {args.cpus} CPU / 512 MiB; rates={rates}', flush=True)
        try:
            command(docker_run)
            container_id = cidfile.read_text(encoding='ascii').strip()
            initial = inspect(container_id)
            cpu = initial['HostConfig'].get('NanoCpus', 0)
            metadata['limits_verified'] = (cpu == int(args.cpus * 10**9)
                                           and initial['HostConfig']['Memory'] == MEMORY
                                           and initial['HostConfig'].get('MemorySwap') == MEMORY)
            if not metadata['limits_verified']:
                raise RuntimeError('Docker inspect не подтвердил точные ограничения CPU/RAM')
            metadata['container_id'] = initial['Id']
            metadata['image_id'] = initial['Image']
            wait_ready()
            with (directory / 'smoke.log').open('w') as log:
                smoke_env = {**env, 'K6_WEB_DASHBOARD': 'false'}
                result = subprocess.run(['k6', 'run', '--config', str(k6_config), '--vus', '5', '--duration', '15s',
                                         '--summary-export', str(directory / 'smoke-summary.json'), 'smoke.js'],
                                        cwd=ROOT, env=smoke_env, stdout=log, stderr=subprocess.STDOUT)
            if result.returncode:
                raise RuntimeError(f'Smoke завершился с кодом {result.returncode}. См. {directory / "smoke.log"}')
            smoke = json.loads((directory / 'smoke-summary.json').read_text(encoding='utf-8'))
            checks = smoke.get('metrics', {}).get('checks', {})
            success = checks.get('values', checks).get('rate', checks.get('value'))
            if success != 1:
                raise RuntimeError('Smoke не дал 100% успешных checks; capacity не запущен. См. smoke.log')
            print('Smoke: 100% checks. Проверка сбора Docker CPU/RAM...', flush=True)
            monitor = Monitor(container_id, directory)
            monitor.wait_for_docker()
            print('Docker CPU/RAM поступают. Запуск capacity (около 125 секунд)...', flush=True)
            capacity_env = {**env, 'RATES': ','.join(map(str, rates)),
                            'SUMMARY_PATH': str(directory / 'summary.json'),
                            'K6_WEB_DASHBOARD': 'true', 'K6_WEB_DASHBOARD_PORT': '-1',
                            'K6_WEB_DASHBOARD_PERIOD': '1s',
                            'K6_WEB_DASHBOARD_EXPORT': str(directory / 'capacity_report.html')}
            with (directory / 'k6.log').open('w') as log:
                process = subprocess.Popen(['k6', 'run', '--config', str(k6_config), 'capacity_test.js'], cwd=ROOT, env=capacity_env,
                                           stdout=log, stderr=subprocess.STDOUT)
                monitor.generator(process.pid)
                metadata['k6_exit'] = process.wait()
            process = None
            monitor.close()
            monitor = None
            final = inspect(container_id)
            metadata['oom_killed'] = final['State'].get('OOMKilled')
            metadata['container_exit'] = final['State'].get('ExitCode')
            if metadata['k6_exit'] not in (0, 99):
                raise RuntimeError(f"Ошибка k6: код {metadata['k6_exit']}; проверьте k6.log")
            summary = json.loads((directory / 'summary.json').read_text(encoding='utf-8'))
            last_analysis = analyze(summary, read_lines(directory / 'docker-stats.jsonl'), read_lines(directory / 'generator.jsonl'))
            (directory / 'analysis.json').write_text(json.dumps(last_analysis, indent=2))
            report = render_report(last_analysis, metadata)
            (directory / 'REPORT.md').write_text(report, encoding='utf-8')
            if any(row['server_samples'] < 3 for row in last_analysis['rows']):
                raise RuntimeError(f'Недостаточно реальных docker stats; неполный отчёт: {directory / "REPORT.md"}')
            shutil.copyfile(directory / 'capacity_report.html', published_dashboard)
            published_report.write_text(report, encoding='utf-8')
            last_directory = directory
        finally:
            if process and process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=20)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
            if monitor:
                monitor.close()
            if container_id is None and cidfile.is_file():
                container_id = cidfile.read_text(encoding='ascii').strip()
            if container_id:
                with (directory / 'container.log').open('w') as log:
                    subprocess.run(['docker', 'logs', container_id], stdout=log, stderr=subprocess.STDOUT)
                try:
                    (directory / 'docker-inspect.json').write_text(json.dumps(inspect(container_id), indent=2))
                except RuntimeError:
                    pass
                subprocess.run(['docker', 'rm', '-f', container_id], stdout=subprocess.DEVNULL, check=False)
            (directory / 'metadata.json').write_text(json.dumps(metadata, indent=2), encoding='utf-8')
        if any(not row['slo'] or not row['delivered'] for row in last_analysis['rows']):
            break
        if attempt >= args.max_attempts:
            break
        updated = [min(value * 2, 10000) for value in rates]
        if updated == rates or len(set(updated)) < 5:
            break
        rates = updated
        print('Все ступени прошли: повторяем на свежем контейнере с удвоенной нагрузкой.', flush=True)
    if not last_directory:
        raise RuntimeError('Нет результатов capacity')
    print(f'Готово: {published_report.name}, {published_dashboard.name}; '
          f'исходные измерения: {last_directory.relative_to(ROOT)}', flush=True)
    print('Код k6=99 означает зафиксированное нарушение thresholds и ожидаем при поиске предела.', flush=True)


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, ValueError, OSError) as error:
        print(f'Ошибка: {error}', file=sys.stderr)
        raise SystemExit(1)
