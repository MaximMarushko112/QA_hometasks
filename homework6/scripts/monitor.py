"""Сбор docker stats и показателей процесса генератора на Linux и Windows."""
import json
import math
import os
from pathlib import Path
import re
import subprocess
import threading
import time


TERMINAL_CONTROL = re.compile(r'\x1b\[[0-?]*[ -/]*[@-~]')


def memory_bytes(text):
    value = text.split('/')[0].strip()
    match = re.fullmatch(r'([\d.]+)\s*([A-Za-z]+)', value)
    if not match:
        return None
    units = {'B': 1, 'kB': 1000, 'KB': 1000, 'KiB': 1024, 'MB': 10**6,
             'MiB': 1024**2, 'GB': 10**9, 'GiB': 1024**3, 'TB': 10**12, 'TiB': 1024**4}
    factor = units.get(match[2])
    return float(match[1]) * factor if factor else None


def docker_sample(line, epoch):
    # Streaming docker stats добавляет управляющие последовательности даже к JSON.
    raw = json.loads(TERMINAL_CONTROL.sub('', line))
    cpu = float(raw['CPUPerc'].rstrip('%'))
    memory = memory_bytes(raw['MemUsage'])
    if not math.isfinite(cpu) or cpu < 0 or memory is None or not math.isfinite(memory):
        raise ValueError('Docker stats did not contain valid CPU and memory values')
    return {'epoch': epoch, 'cpu_percent': cpu, 'memory_bytes': memory, 'raw': raw}


def linux_usage(pid):
    # Имя процесса в /proc/PID/stat может содержать пробелы и скобки.
    fields = Path(f'/proc/{pid}/stat').read_text().rsplit(')', 1)[1].split()
    cpu_seconds = (int(fields[11]) + int(fields[12])) / os.sysconf('SC_CLK_TCK')
    return cpu_seconds, int(fields[21]) * os.sysconf('SC_PAGE_SIZE')


def windows_usage(pid, stop_event):
    # Один PowerShell-процесс на прогон. PID передаётся числом из Popen.
    script = f'''
    while ($true) {{
        $process = Get-Process -Id {pid:d} -ErrorAction SilentlyContinue
        if ($null -eq $process) {{ break }}
        [Console]::WriteLine(('{{0}} {{1}}' -f $process.TotalProcessorTime.TotalSeconds, $process.WorkingSet64))
        Start-Sleep -Seconds 1
    }}
    '''
    with subprocess.Popen(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', script],
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True) as helper:
        try:
            for line in helper.stdout:
                if stop_event.is_set():
                    break
                cpu, rss = line.split()
                yield float(cpu.replace(',', '.')), int(rss)
        finally:
            if helper.poll() is None:
                helper.terminate()


class Monitor:
    def __init__(self, container, directory):
        self.directory = directory
        self.stop_event = threading.Event()
        self.first_docker_sample = threading.Event()
        with (directory / 'docker-stats-errors.log').open('w', encoding='utf-8') as errors:
            self.process = subprocess.Popen(
                ['docker', 'stats', '--format', '{{json .}}', container],
                stdout=subprocess.PIPE, stderr=errors, text=True, encoding='utf-8',
            )
        self.docker_thread = threading.Thread(target=self._docker, daemon=True)
        self.docker_thread.start()
        self.generator_thread = None

    def _docker(self):
        with (self.directory / 'docker-stats.jsonl').open('w', encoding='utf-8') as stream:
            for line in self.process.stdout:
                if not TERMINAL_CONTROL.sub('', line).strip():
                    continue
                try:
                    record = docker_sample(line, time.time())
                    stream.write(json.dumps(record) + '\n')
                    stream.flush()
                    self.first_docker_sample.set()
                except (ValueError, KeyError, TypeError):
                    with (self.directory / 'docker-stats-invalid.log').open('a', encoding='utf-8') as invalid:
                        invalid.write(repr(line) + '\n')

    def wait_for_docker(self, timeout=10):
        if not self.first_docker_sample.wait(timeout):
            raise RuntimeError(f'Docker stats не вернул CPU/RAM за {timeout} с. См. логи в {self.directory}')

    def generator(self, pid):
        self.generator_thread = threading.Thread(target=self._generator, args=(pid,), daemon=True)
        self.generator_thread.start()

    def _generator(self, pid):
        usage = windows_usage(pid, self.stop_event) if os.name == 'nt' else self._linux_samples(pid)
        previous = None
        with (self.directory / 'generator.jsonl').open('w') as stream:
            try:
                for cpu_seconds, rss_bytes in usage:
                    monotonic = time.monotonic()
                    cpu_percent = ((cpu_seconds - previous[1]) / (monotonic - previous[0]) * 100
                                   if previous and monotonic > previous[0] else None)
                    previous = (monotonic, cpu_seconds)
                    now = time.time()
                    stream.write(json.dumps({'epoch': now, 'cpu_percent': cpu_percent,
                                             'rss_bytes': rss_bytes}) + '\n')
                    stream.flush()
            except (OSError, ValueError, IndexError) as error:
                (self.directory / 'generator-error.log').write_text(str(error), encoding='utf-8')
            finally:
                usage.close()

    def _linux_samples(self, pid):
        while not self.stop_event.wait(1):
            try:
                yield linux_usage(pid)
            except FileNotFoundError:
                return

    def close(self):
        self.stop_event.set()
        self.process.terminate()
        try:
            self.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()
        self.docker_thread.join(timeout=5)
        self.process.stdout.close()
        if self.generator_thread:
            self.generator_thread.join(timeout=5)
