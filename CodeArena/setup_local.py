"""Safe local configuration and runtime checks for Windows and Python 3.11+."""
import os
import re
from pathlib import Path

ROOT=Path(__file__).resolve().parent

def ensure_env():
    env=ROOT/'.env'
    if not env.exists():
        env.write_text((ROOT/'.env.example').read_text(encoding='utf-8'),encoding='utf-8')
    source=env.read_text(encoding='utf-8')
    match=re.search(r'^SECRET_KEY=(.*)$',source,re.M)
    if not match or not match.group(1).strip():
        secret=os.urandom(48).hex()
        if match: source=source[:match.start(1)]+secret+source[match.end(1):]
        else: source='SECRET_KEY='+secret+'\n'+source
        env.write_text(source,encoding='utf-8')
        print('Generated a local Flask secret key in .env.')
    else:
        print('A local Flask secret key is configured.')
    print('Database credentials remain private in .env; edit DB_USER and DB_PASSWORD before initializing MySQL.')

def verify():
    from dotenv import load_dotenv
    load_dotenv(ROOT/'.env')
    from config import Config
    from services.python_runner import run_python, RunnerUnavailable
    print('Python runtime:')
    try:
        output=run_python('a, b = map(int, input().split())\nprint(a+b)','10 20')
        if output.strip()!='30': raise RuntimeError('Expected self-test output 30, got '+repr(output))
        print('  PASS CPython WASI self-test (stdin/stdout).')
    except RunnerUnavailable as exc:
        print('  NOT TESTED '+str(exc))
    print('MySQL:')
    if not Config.DB_USER:
        print('  NOT TESTED DB_USER/DB_PASSWORD are not configured.')
    else:
        try:
            import mysql.connector
            conn=mysql.connector.connect(host=Config.DB_HOST,port=Config.DB_PORT,user=Config.DB_USER,password=Config.DB_PASSWORD,connection_timeout=3)
            cur=conn.cursor();cur.execute('SELECT VERSION()');version=cur.fetchone()[0];cur.close();conn.close()
            print('  PASS Connected to MySQL '+version)
        except Exception as exc:
            print('  FAIL MySQL connection: '+str(exc))
            return 1
    print('Browser Pyodide is verified by its actual worker self-test when a coding workspace opens.')
    return 0

if __name__=='__main__':
    import sys
    command=sys.argv[1] if len(sys.argv)>1 else 'ensure-env'
    if command=='ensure-env': ensure_env()
    elif command=='verify': raise SystemExit(verify())
    else: raise SystemExit('Usage: setup_local.py [ensure-env|verify]')
