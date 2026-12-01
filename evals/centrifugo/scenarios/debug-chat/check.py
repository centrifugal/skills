import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))
from common import *

def main(project):
    base = int(os.environ.get('CHECK_PORT_BASE', '18050'))
    run_dir = os.environ.get('CHECK_RUN_DIR', project)
    if not os.path.isdir(os.path.join(project, 'node_modules')):
        run(['npm', 'install', '--silent'], cwd=project, timeout=300)
    srv = start_centrifugo(os.path.join(project, 'config.json'), base, log=os.path.join(run_dir, 'check-centrifugo.log'))
    env = dict(os.environ, PORT=str(base))
    cl = Proc(['node', 'client.mjs'], cwd=project, env=env, log=os.path.join(run_dir, 'check-client.log'))
    try:
        time.sleep(3)
        code, out = run(['node', 'publish.mjs'], cwd=project, env=env, timeout=30)
        deadline = time.time() + 10
        while time.time() < deadline and cl.alive():
            time.sleep(0.2)
        got = cl.output()
        check('MESSAGE' in got and 'hello room' in got, 'client did not receive the message; client output: %s; publish output: %s' % (got[-600:], out[-300:]))
        return 'message delivered'
    finally:
        cl.stop(); srv.stop()

main_wrapper(main)
