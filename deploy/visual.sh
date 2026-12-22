#!/bin/sh
set -eu
Xvfb :99 -screen 0 1366x900x24 -nolisten tcp -extension MIT-SHM -ac &
sleep 1
x11vnc -display :99 -noshm -localhost -nopw -forever -shared -rfbport 5900 -quiet -bg
exec websockify --web=/usr/share/novnc 0.0.0.0:6080 127.0.0.1:5900
