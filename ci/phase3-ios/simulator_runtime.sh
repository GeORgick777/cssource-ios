#!/usr/bin/env bash
# Start the Simulator build of the engine in a headless iOS Simulator and collect
# the evidence of that run for check_simulator_runtime.py.
#
# The script does not decide whether the engine passed. It boots a Simulator,
# installs the .app bundle, starts the application with IOS_AUTOSTART_ARGS set
# (patch_ios_unattended.py: the launch alert is skipped) and waits until the
# process has ended, has reported its first game content requirement or has
# stopped writing output. Then it copies what the run produced into the evidence
# directory:
#
#   build-version.txt   vtool -show-build of hl2_launcher              bundle stage
#   console.txt         stdout/stderr of the process as simctl received
#                       them (simctl launch --console)                 angle, terminal
#   system-log.txt      unified log of the process (log show)          unattended start
#   boot_diag.log       Documents/boot_diag.log of the app container   boot stage
#   engine.log          engine.log of the run, when it was written     terminal stage
#   crash-reports.txt   crash reports written for the process          stability stage
#   screenshot.png      the Simulator screen before the process was terminated
#   run.txt             device, timing and the reason the wait ended
#
# Usage: simulator_runtime.sh EVIDENCE_DIR APP_BUNDLE BUNDLE_ID
# Environment: AUTOSTART_ARGS (default "-gl_dump_strings"), WAIT_SECONDS (240),
# IDLE_SECONDS (60). Exit status 0 once the evidence is collected, whatever the
# engine did; 1 when it could not be collected (no Simulator, boot or install
# failure). Written for the /bin/bash 3.2 of the macOS runner.
set -euo pipefail

EVIDENCE="${1:?usage: simulator_runtime.sh EVIDENCE_DIR APP_BUNDLE BUNDLE_ID}"
APP="${2:?usage: simulator_runtime.sh EVIDENCE_DIR APP_BUNDLE BUNDLE_ID}"
BUNDLE_ID="${3:?usage: simulator_runtime.sh EVIDENCE_DIR APP_BUNDLE BUNDLE_ID}"
[ "$#" -eq 3 ] || { echo "usage: simulator_runtime.sh EVIDENCE_DIR APP_BUNDLE BUNDLE_ID" >&2; exit 2; }
AUTOSTART_ARGS="${AUTOSTART_ARGS:--gl_dump_strings}"
WAIT_SECONDS="${WAIT_SECONDS:-240}"
IDLE_SECONDS="${IDLE_SECONDS:-60}"

if [ ! -f "$APP/hl2_launcher" ]; then
	echo "ERROR: $APP/hl2_launcher not found" >&2
	exit 1
fi
mkdir -p "$EVIDENCE"
record() {
	echo "$*" | tee -a "$EVIDENCE/run.txt"
}

# The newest available iPhone runtime of the runner, picked as in ios-phase3-bootstrap.yml.
selection="$(xcrun simctl list devices -j | python3 -c \
	'import json, sys; data=json.load(sys.stdin); choices=[(runtime, device["udid"], device["name"]) for runtime, devices in data["devices"].items() if runtime.startswith("com.apple.CoreSimulator.SimRuntime.iOS-") for device in devices if device.get("isAvailable") and device["name"].startswith("iPhone ")]; print("\t".join(sorted(choices)[-1]) if choices else "")')"
IFS=$'\t' read -r runtime udid device_name <<< "$selection"
[ -n "$udid" ] || { echo "ERROR: no available iPhone Simulator on this runner" >&2; exit 1; }

record "commit=${GITHUB_SHA:-unknown}"
record "app=$APP"
record "bundle_id=$BUNDLE_ID"
record "autostart_args=$AUTOSTART_ARGS"
record "runtime=$runtime"
record "device=$device_name"
record "udid=$udid"
xcrun vtool -show-build "$APP/hl2_launcher" > "$EVIDENCE/build-version.txt" 2>&1 \
	|| record "vtool -show-build failed"

shutdown_simulator() {
	xcrun simctl shutdown "$udid" >/dev/null 2>&1 || true
}
trap shutdown_simulator EXIT

# boot fails only when the device is booted already; bootstatus then waits for the boot to finish.
xcrun simctl boot "$udid" 2>&1 | tee -a "$EVIDENCE/run.txt" || true
xcrun simctl bootstatus "$udid" -b 2>&1 | tee "$EVIDENCE/boot.txt"
xcrun simctl uninstall "$udid" "$BUNDLE_ID" >/dev/null 2>&1 || true
xcrun simctl install "$udid" "$APP" 2>&1 | tee -a "$EVIDENCE/run.txt"

# Documents of the data container receives boot_diag.log (launcher_main/main.cpp, launcher/launcher.cpp).
container="$(xcrun simctl get_app_container "$udid" "$BUNDLE_ID" data 2>/dev/null || true)"
documents=""
if [ -n "$container" ] && [ -d "$container/Documents" ]; then
	documents="$container/Documents"
	rm -f "$documents/boot_diag.log" "$documents/engine.log"
	record "documents=$documents"
else
	record "documents directory not present before the first start"
fi
# LauncherMain() makes the bundle directory the working directory (launcher/launcher.cpp) before
# PreInit() opens engine.log there; the Simulator does not enforce the read-only bundle of a device.
installed="$(xcrun simctl get_app_container "$udid" "$BUNDLE_ID" app 2>/dev/null || true)"
record "installed_app=$installed"

touch "$EVIDENCE/.start"
console="$EVIDENCE/console.txt"
: > "$console"
SIMCTL_CHILD_IOS_AUTOSTART_ARGS="$AUTOSTART_ARGS" xcrun simctl launch --console "$udid" "$BUNDLE_ID" > "$console" 2>&1 &
console_pid=$!
record "console_pid=$console_pid"

# simctl launch --console blocks until the application exits, so it runs in the background and
# the wait ends on the first of: the process ended, its terminal gameinfo.txt message, no new
# output for IDLE_SECONDS, WAIT_SECONDS.
started=$SECONDS
last_size=0
last_change=$SECONDS
reason="the process ended"
while :; do
	kill -0 "$console_pid" 2>/dev/null || break
	size="$(wc -c < "$console" | tr -d '[:space:]')"
	if [ "$size" != "$last_size" ]; then
		last_size="$size"
		last_change=$SECONDS
	fi
	if grep -q -F -e "gameinfo.txt doesn't exist in subdirectory " -e "gameinfo.txt is missing." "$console"; then
		reason="the process reported its gameinfo.txt requirement"
		break
	fi
	if [ "$size" -gt 0 ] && [ $((SECONDS - last_change)) -ge "$IDLE_SECONDS" ]; then
		reason="console output stopped growing for $IDLE_SECONDS seconds"
		break
	fi
	if [ $((SECONDS - started)) -ge "$WAIT_SECONDS" ]; then
		reason="waited $WAIT_SECONDS seconds"
		break
	fi
	sleep 2
done
record "wait ended after $((SECONDS - started))s: $reason"

# Error() ends in a message box and _exit(1); give a process that just reported its terminal
# message time to end by itself before it is terminated.
if [ "$reason" = "the process reported its gameinfo.txt requirement" ]; then
	for _ in 1 2 3 4 5; do
		kill -0 "$console_pid" 2>/dev/null || break
		sleep 2
	done
fi
xcrun simctl io "$udid" screenshot "$EVIDENCE/screenshot.png" > "$EVIDENCE/screenshot.txt" 2>&1 \
	|| record "screenshot failed"

if kill -0 "$console_pid" 2>/dev/null; then
	record "the process was still running: terminating it"
	xcrun simctl terminate "$udid" "$BUNDLE_ID" 2>&1 | tee -a "$EVIDENCE/run.txt" || true
	for _ in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15; do
		kill -0 "$console_pid" 2>/dev/null || break
		sleep 2
	done
	if kill -0 "$console_pid" 2>/dev/null; then
		record "simctl launch --console did not return after the terminate: stopping it"
		kill "$console_pid" 2>/dev/null || true
	fi
else
	record "the process had ended before simctl terminate"
fi
console_status=0
wait "$console_pid" || console_status=$?
echo "$console_status" > "$EVIDENCE/console-exit.txt"
record "console_exit_status=$console_status"

sleep 3
xcrun simctl spawn "$udid" log show --last 15m --style compact \
	--predicate 'process == "hl2_launcher"' > "$EVIDENCE/system-log.txt" 2>&1 \
	|| record "log show failed"

for name in boot_diag.log engine.log; do
	if [ -n "$documents" ] && [ -f "$documents/$name" ]; then
		cp "$documents/$name" "$EVIDENCE/$name"
		record "copied $name ($(wc -c < "$EVIDENCE/$name" | tr -d '[:space:]') bytes)"
	else
		record "$name was not written to Documents"
	fi
done
if [ ! -f "$EVIDENCE/engine.log" ] && [ -n "$installed" ] && [ -f "$installed/engine.log" ]; then
	cp "$installed/engine.log" "$EVIDENCE/engine.log"
	record "copied engine.log from the installed bundle"
fi
if [ -n "$documents" ]; then
	ls -la "$documents" > "$EVIDENCE/documents-listing.txt" 2>&1 || true
fi

# A crashing Simulator application is reported by the host's ReportCrash under the process name.
: > "$EVIDENCE/crash-reports.txt"
reports="$HOME/Library/Logs/DiagnosticReports"
if [ -d "$reports" ]; then
	find "$reports" -type f -newer "$EVIDENCE/.start" \( -name 'hl2_launcher*' -o -name 'SourceEngine*' \) \
		> "$EVIDENCE/crash-report-files.txt" || true
	while IFS= read -r report; do
		[ -f "$report" ] || continue
		{
			echo "===== $report ====="
			head -n 150 "$report"
		} >> "$EVIDENCE/crash-reports.txt"
		record "crash report: $report"
	done < "$EVIDENCE/crash-report-files.txt"
fi
record "crash reports: $(grep -c '^===== ' "$EVIDENCE/crash-reports.txt" || true)"

xcrun simctl shutdown "$udid" 2>&1 | tee -a "$EVIDENCE/run.txt" || true
trap - EXIT

echo "--- $console (last 60 lines) ---"
tail -n 60 "$console" || true
exit 0
