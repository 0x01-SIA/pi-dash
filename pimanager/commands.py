import re
import shlex

SAMPLE = r"""export LC_ALL=C
echo @host
uname -n
echo @kernel
uname -r
echo @model
tr -d '\000' < /proc/device-tree/model
echo
echo @os
grep '^PRETTY_NAME=' /etc/os-release
echo @uptime
cat /proc/uptime
echo @load
cat /proc/loadavg
echo @cpu
head -1 /proc/stat
echo @memory
cat /proc/meminfo
echo @temp
for z in /sys/class/thermal/thermal_zone*; do
  case "$(cat "$z/type")" in *cpu*|*soc*) cat "$z/temp"; break;; esac
done
echo @frequency
cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq
echo @throttle
vcgencmd get_throttled 2>/dev/null
echo @arch
uname -m
echo @disk
df -Pk /
echo @net
cat /proc/net/dev
echo @addresses
ip -o addr show
echo @links
for d in /sys/class/net/*; do
  state=- mac=- speed=- physical=0
  [ -e "$d/device" ] && physical=1
  read -r state < "$d/operstate" || state=-
  read -r mac < "$d/address" || mac=-
  read -r speed < "$d/speed" 2>/dev/null || speed=-
  printf '%s %s %s %s %s\n' "${d##*/}" "$state" "$mac" "$speed" "$physical"
done
echo @wireless
cat /proc/net/wireless 2>/dev/null || :"""

PROCESSES = r"""export LC_ALL=C
echo @cpu
head -1 /proc/stat
echo @memory
head -1 /proc/meminfo
echo @stat
for f in /proc/[0-9]*/stat; do
  IFS= read -r line < "$f" && printf '%s\n' "$line"
done 2>/dev/null
echo @processes
ps -ww -eo pid=,user:32=,rss=,args="""

SERVICES = r"""export LC_ALL=C
echo @uptime
cat /proc/uptime
echo @cores
grep -c '^cpu[0-9]' /proc/stat
echo @services
if units=$(systemctl show --all --no-pager -p Id,ActiveState,SubState,UnitFileState,MainPID,MemoryCurrent,CPUUsageNSec,InvocationID,ControlGroup '*.service'); then
  printf '%s\n' "$units"
  echo @cgroups
  # Read unified cgroup counters when systemd omits resource properties.
  if [ -d /sys/fs/cgroup ]; then
    printf '%s\n' "$units" | while IFS= read -r line; do
      case "$line" in ControlGroup=/*.service) group=${line#ControlGroup=} ;; *) continue ;; esac
      dir=/sys/fs/cgroup$group
      memory=- usec=-
      if [ -r "$dir/memory.current" ]; then read -r memory < "$dir/memory.current" || memory=-; fi
      if [ "$memory" = - ] && [ -r "/sys/fs/cgroup/memory$group/memory.usage_in_bytes" ]; then
        read -r memory < "/sys/fs/cgroup/memory$group/memory.usage_in_bytes" || memory=-
      fi
      if [ -r "$dir/cpu.stat" ]; then
        while read -r field value; do
          if [ "$field" = usage_usec ]; then usec=$value; break; fi
        done < "$dir/cpu.stat"
      fi
      printf '%s %s %s\n' "$group" "$usec" "$memory"
    done
  fi
else
  echo @fallback
  systemctl list-unit-files --type=service --no-pager --no-legend --plain || :
  echo @units
  systemctl list-units --all --type=service --no-pager --no-legend --plain || exit 1
fi
echo @rss
# procps may lack libsystemd support. Resolve membership directly in procfs.
ps -eo pid=,rss= 2>/dev/null | awk '
  $1 ~ /^[0-9]+$/ && $2 ~ /^[0-9]+$/ {
    file = "/proc/" $1 "/cgroup"
    while ((getline line < file) > 0) {
      if (line !~ /^(0::|[0-9]+:name=systemd:)/) continue
      n = split(line, path, "/")
      for (i = n; i > 0; i--) {
        if (path[i] ~ /[.]service$/) {
          print $2, path[i]
          break
        }
      }
      break
    }
    close(file)
  }' || :"""

SYSTEM = r"""export LC_ALL=C
tz=$(timedatectl show -p Timezone --value 2>/dev/null)
case "$tz" in ''|-|n/a)
  tz=$(readlink -f /etc/localtime 2>/dev/null)
  case "$tz" in */zoneinfo/*) tz=${tz#*/zoneinfo/} ;; *) tz=$(head -n 1 /etc/timezone 2>/dev/null) ;; esac
esac
lang=$(localectl status --no-pager 2>/dev/null | sed -n 's/.*LANG=\([^[:space:]]*\).*/\1/p' | head -n 1)
if [ -z "$lang" ]; then
  for file in /etc/locale.conf /etc/default/locale; do
    [ -r "$file" ] || continue
    lang=$(sed -n 's/^[[:space:]]*LANG[[:space:]]*=[[:space:]]*\([^[:space:]#]*\).*/\1/p' "$file" | head -n 1)
    [ -n "$lang" ] && break
  done
fi
printf '%s\n%s\n' "$tz" "$lang" """


SETTINGS = {
    "Hostname": (
        "hostnamectl set-hostname ",
        r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?",
    ),
    "Timezone": (
        "timedatectl set-timezone ",
        r"[A-Za-z][A-Za-z0-9_+-]*(?:/[A-Za-z0-9_+-]+)*",
    ),
    "Locale": ("localectl set-locale LANG=", r"[A-Za-z][A-Za-z0-9_@.-]*"),
}
ACTIONS = ("start", "stop", "restart", "enable", "disable")


def setting(name, value):
    prefix, pattern = SETTINGS[name]
    if len(value) > 128 or not re.fullmatch(pattern, value):
        raise ValueError("Invalid " + name.lower())
    return "sudo -n " + prefix + shlex.quote(value)


def service(action, unit):
    if not re.fullmatch(r"[A-Za-z0-9_@:.\\-]+\.service", unit):
        raise ValueError("Invalid unit")
    unit = shlex.quote(unit)
    if action == "logs":
        return "journalctl --no-pager -n 100 --unit=" + unit
    if action == "status":
        return "systemctl --no-pager --full status -- " + unit + " || [ $? -eq 3 ]"
    if action not in ACTIONS:
        raise ValueError("Invalid action")
    return "sudo -n systemctl " + action + " -- " + unit


CHOICES = r"""
echo @Timezone
timedatectl list-timezones --no-pager 2>/dev/null || awk '!/^#/ {print $3}' /usr/share/zoneinfo/zone.tab 2>/dev/null || :
echo @Locale
localectl list-locales --no-pager 2>/dev/null || locale -a 2>/dev/null || :"""
