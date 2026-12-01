import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))
from common import main_wrapper
from client_sub_check import check_subscriber

main_wrapper(lambda p: check_subscriber(p, [['dotnet', 'build', 'Sub.csproj', '-o', 'out']], ['dotnet', 'out/Sub.dll']))
