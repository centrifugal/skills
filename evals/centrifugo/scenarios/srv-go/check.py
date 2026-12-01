import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))
from common import main_wrapper
from server_sdk_check import check_server_sdk

main_wrapper(lambda p: check_server_sdk(p, [['go', 'build', '-o', 'notify', '.']], ['./notify']))
