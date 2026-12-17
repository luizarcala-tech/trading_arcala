"""Compatibilidade: o analista agora atende todos os robôs. Use tools/analista.py."""
import os, runpy, sys
if '--robo' not in sys.argv:
    sys.argv[1:1] = ['--robo', 'bluedragon']
runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'analista.py'), run_name='__main__')
