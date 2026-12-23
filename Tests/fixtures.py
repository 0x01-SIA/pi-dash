FIRST = """@host
raspberrypi
@model
Raspberry Pi 4 Model B Rev 1.4
@kernel
6.6.51+rpt-rpi-v8
@os
PRETTY_NAME="Debian GNU/Linux 12 (bookworm)"
@uptime
1234.00 4567.89
@load
0.21 0.34 0.45 1/300 458
@cpu
cpu  100 0 50 850 10 0 0 0 0 0
@memory
MemTotal:        4000000 kB
MemAvailable:    1000000 kB
SwapTotal:        200000 kB
SwapFree:         180000 kB
@temp
48250
@disk
Filesystem 1024-blocks Used Available Capacity Mounted on
/dev/root 100000 33000 67000 33% /
@net
Inter-| Receive | Transmit
 eth0: 1000 2 0 0 0 0 0 0 2000 3 0 0 0 0 0 0
@frequency
1500000
@throttle
throttled=0x40000
@links
eth0 up aa:bb:cc:dd:ee:ff 1000 1
wlan0 up aa:bb:cc:dd:ee:fa - 1
tun0 unknown - - 0
@wireless
wlan0: 0000 70. -52. -256
@net
tun0: 1000 2 0 0 0 0 0 0 2000
@addresses
2: eth0    inet 192.168.1.4/24 brd 192.168.1.255 scope global eth0"""
NEXT = """@host
raspberrypi
@uptime
1239.00 4580.03
@links
eth0 up aa:bb:cc:dd:ee:ff 1000 1
tun0 unknown - - 0
@net
tun0: 6000 3 0 0 0 0 0 0 3000
@cpu
cpu 125 0 50 925 10 0 0 0 0 0
@net
 eth0: 6000 3 0 0 0 0 0 0 3000 4 0 0 0 0 0 0"""
UNITS = """@uptime
100.00 400.00
@cores
4
@services
MainPID=23
Id=worker.service
ActiveState=active
SubState=running
InvocationID=abc
UnitFileState=enabled
CPUUsageNSec=1000000000
MemoryCurrent=32000000

Id=other.service
ActiveState=inactive
SubState=dead
MainPID=0
MemoryCurrent=18446744073709551615
CPUUsageNSec=[not set]"""
PROC = """@cpu
cpu  {total} 0 0 0 0 0 0 0 20 10
@memory
MemTotal: 4000 kB
@stat
42 (test ) task) S 1 2 3 4 5 6 7 8 9 10 {ticks} 10 0 0 0 0 0 0 {start} 1 2
99 (gone) S
@processes
   42 pi                             1000 /bin/test --arg two  spaces
   99 pi                             2000 exited"""
