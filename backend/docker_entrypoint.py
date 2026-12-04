"""Container start-up for the backend.

1. wait until PostgreSQL accepts connections;
2. apply migrations;
3. load demo data (only when SEED_DEMO=1; seed_demo skips if the data already exists);
4. replace this process with gunicorn.

Written in Python instead of a shell script, so Windows line endings cannot break it.
"""

import os
import subprocess
import sys
import time

import psycopg


def wait_for_database(timeout: int = 60) -> None:
    params = {
        'host': os.getenv('POSTGRES_HOST', 'db'),
        'port': os.getenv('POSTGRES_PORT', '5432'),
        'dbname': os.getenv('POSTGRES_DB', 'edu_platform'),
        'user': os.getenv('POSTGRES_USER', 'edu_user'),
        'password': os.getenv('POSTGRES_PASSWORD', ''),
    }
    deadline = time.monotonic() + timeout
    while True:
        try:
            psycopg.connect(connect_timeout=3, **params).close()
            print('Database is ready.', flush=True)
            return
        except psycopg.OperationalError:
            if time.monotonic() > deadline:
                sys.exit('Database is not available, giving up.')
            print('Waiting for the database...', flush=True)
            time.sleep(2)


def manage(*args: str) -> None:
    subprocess.run([sys.executable, 'manage.py', *args], check=True)


if __name__ == '__main__':
    if os.getenv('DB_ENGINE') == 'postgres':
        wait_for_database()
    manage('migrate', '--noinput')
    if os.getenv('SEED_DEMO', '0').lower() in ('1', 'true', 'yes'):
        manage('seed_demo')

    workers = os.getenv('GUNICORN_WORKERS', '3')
    os.execvp('gunicorn', ['gunicorn', 'config.wsgi:application', '--bind', '0.0.0.0:8000',
                           '--workers', workers, '--access-logfile', '-'])
