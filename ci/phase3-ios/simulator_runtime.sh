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
#                       them (simctl launch --console)                 angle, order, terminal
#   system-log.txt      unified log of the process (log show)          unattended start
#   boot_diag.log       Documents/boot_diag.log of the app container   boot stage
#   engine.log          engine.log of the run, when it was written     terminal stage
#   timestamped.log     timestamped.log of the run, when written       run report
#   crash-reports.txt   crash reports written for the process          stability stage
#   screenshot.png      the Simulator screen before the process was terminated
#   run.txt             device, timing and the reason the wait ended
#   installed-signature.txt  codesign -d of hl2_launcher where it was installed
#   signature-probe.txt one line per ad-hoc signature form a small probe program
#                       was started in (signature-probe-<form>.txt holds the output
#                       of each, signature-probe-crash-reports.txt their crash reports)
#   host-system-log.txt unified log of the host kernel and amfid around the starts
#
# Two starts of the same Simulator build share this script; check_simulator_runtime.py
# tells them apart with --profile:
#   content-free   no GAMEINFO_FILE. The first game content requirement, the missing
#                  hl2/gameinfo.txt, is what ends the start.
#   lifecycle      GAMEINFO_FILE is copied to hl2/gameinfo.txt of Documents before the
#                  start and AUTOSTART_ARGS adds -profile, so the start goes past that
#                  requirement until the process ends by itself or the wait is over.
#
# The working directory of the process is Documents: IOS_LaunchDialog() of
# launcher_main/ios/Launchdiag.m changes to it, and the unattended block of
# patch_ios_unattended.py does the same before it returns. LauncherMain() cannot change
# it from there: GetExecutableName() of launcher/launcher.cpp has no POSIX form, so
# GetBaseDirectory() stays empty and the chdir() to it changes nothing. The engine
# therefore opens hl2/gameinfo.txt (the default mod of launcher/launcher.cpp; -game is
# not passed) relative to Documents, and that is where the copy goes. run.txt says
# whether it got there (gameinfo_fixture=...).
# timestamped.log lands in the same directory: COM_TimestampedLog() (tier0/dbg.cpp),
# started by -profile, opens the file relative to the working directory.
#
# A process the host kernel kills at exec (run 50319061312: SIGKILL, Code Signature
# Invalid, before dyld ran) writes neither boot_diag.log nor anything to the log of the
# device. Its crash report is copied like any other, the probe shows which signature
# forms this host starts at all, and the kernel's own reason is in host-system-log.txt.
#
# Usage: simulator_runtime.sh EVIDENCE_DIR APP_BUNDLE BUNDLE_ID
# Environment: AUTOSTART_ARGS (default "-gl_dump_strings"), WAIT_SECONDS (240),
# IDLE_SECONDS (60), GAMEINFO_FILE (a gameinfo.txt copied to hl2/gameinfo.txt of
# Documents before the start: the lifecycle profile). Exit status 0 once the evidence
# is collected, whatever the engine did; 1 when it could not be collected (no
# Simulator, boot or install failure, a GAMEINFO_FILE that does not exist). Written
# for the /bin/bash 3.2 of the macOS runner.
set -euo pipefail

EVIDENCE="${1:?usage: simulator_runtime.sh EVIDENCE_DIR APP_BUNDLE BUNDLE_ID}"
APP="${2:?usage: simulator_runtime.sh EVIDENCE_DIR APP_BUNDLE BUNDLE_ID}"
BUNDLE_ID="${3:?usage: simulator_runtime.sh EVIDENCE_DIR APP_BUNDLE BUNDLE_ID}"
[ "$#" -eq 3 ] || { echo "usage: simulator_runtime.sh EVIDENCE_DIR APP_BUNDLE BUNDLE_ID" >&2; exit 2; }
AUTOSTART_ARGS="${AUTOSTART_ARGS:--gl_dump_strings}"
WAIT_SECONDS="${WAIT_SECONDS:-240}"
IDLE_SECONDS="${IDLE_SECONDS:-60}"
GAMEINFO_FILE="${GAMEINFO_FILE:-}"

if [ ! -f "$APP/hl2_launcher" ]; then
	echo "ERROR: $APP/hl2_launcher not found" >&2
	exit 1
fi
if [ -n "$GAMEINFO_FILE" ] && [ ! -f "$GAMEINFO_FILE" ]; then
	echo "ERROR: GAMEINFO_FILE=$GAMEINFO_FILE not found" >&2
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

# The working directory of the process is Documents (see the header): that is where
# boot_diag.log (launcher_main/main.cpp, launcher/launcher.cpp) is written.
container="$(xcrun simctl get_app_container "$udid" "$BUNDLE_ID" data 2>/dev/null || true)"
documents=""
if [ -n "$container" ] && [ -d "$container/Documents" ]; then
	documents="$container/Documents"
	record "documents=$documents"
elif [ -n "$container" ] && mkdir -p "$container/Documents" 2>/dev/null; then
	# IOS_GetDocsDir() (launcher_main/ios/Launchdiag.m) makes Documents when the
	# application first asks for it, too late for the gameinfo.txt of the lifecycle
	# start; the container is a directory of the host, so the script makes it. Not yet
	# seen on a runner: in run 50378640944 Documents existed right after the install.
	documents="$container/Documents"
	record "documents=$documents (created by the script before the first start)"
else
	record "documents directory not present before the first start"
fi
if [ -n "$documents" ]; then
	rm -f "$documents/boot_diag.log" "$documents/engine.log" "$documents/timestamped.log"
fi

# The gameinfo.txt of the lifecycle start goes where the engine opens it (see the
# header). The copy of an earlier start goes first, whether or not a new one follows,
# so that the file the engine finds is the one run.txt names.
if [ -n "$documents" ]; then
	rm -f "$documents/hl2/gameinfo.txt"
fi
if [ -z "$GAMEINFO_FILE" ]; then
	record "gameinfo_fixture not requested: the start is made without a gameinfo.txt"
elif [ -z "$documents" ]; then
	record "gameinfo_fixture not installed: no Documents directory before the first start"
elif mkdir -p "$documents/hl2" && cp "$GAMEINFO_FILE" "$documents/hl2/gameinfo.txt"; then
	record "gameinfo_fixture installed hl2/gameinfo.txt sha256=$(shasum -a 256 "$GAMEINFO_FILE" | cut -d ' ' -f 1) bytes=$(wc -c < "$GAMEINFO_FILE" | tr -d '[:space:]')"
else
	record "gameinfo_fixture not installed: copying $GAMEINFO_FILE to hl2/gameinfo.txt failed"
fi
installed="$(xcrun simctl get_app_container "$udid" "$BUNDLE_ID" app 2>/dev/null || true)"
record "installed_app=$installed"

# The start of the application, in the local time of the host that ``log show --start`` takes:
# the unified log of the host is read from here on, after the run.
started_at="$(date '+%Y-%m-%d %H:%M:%S')"
record "launch_started=$started_at"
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

# A process that just reported its terminal message ends by itself (Error() of the
# launcher, Sys_Error(), or the return of launchermain() the stub ends the process
# with): give it time to do so before it is terminated.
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

# iOS can create the data container, or its Documents directory, on the first start of the
# application rather than at install time: ask again when it was not there before the run.
if [ -z "$documents" ]; then
	container="$(xcrun simctl get_app_container "$udid" "$BUNDLE_ID" data 2>/dev/null || true)"
	if [ -n "$container" ] && [ -d "$container/Documents" ]; then
		documents="$container/Documents"
		record "documents=$documents (created by the run)"
	fi
fi
# All three are written to the working directory of the process, Documents.
for name in boot_diag.log engine.log timestamped.log; do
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
	# What the start left next to the gameinfo.txt it was given.
	ls -la "$documents/hl2" >> "$EVIDENCE/documents-listing.txt" 2>&1 || true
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
record "launch attempts=1"

# What the kernel was shown: the signature of the main executable where it was installed.
if [ -n "$installed" ] && [ -f "$installed/hl2_launcher" ]; then
	{
		codesign -dvvv --verbose=4 "$installed/hl2_launcher" 2>&1 || echo "codesign -dvvv exit status $?"
		codesign -d --entitlements - "$installed/hl2_launcher" 2>&1 || echo "codesign -d --entitlements exit status $?"
	} > "$EVIDENCE/installed-signature.txt" || record "codesign -d of the installed hl2_launcher failed"
fi

# Which ad-hoc signatures this host starts at all. Run 50319061312 ended in SIGKILL (Code
# Signature Invalid) at the only exec of hl2_launcher, before dyld ran, and the policy
# behind that is not public. A program that prints one line is therefore started in the
# three forms the bundle can take, each installed as its own application:
#   linker              as ld signs it (adhoc, linker-signed): the form of the Phase 3
#                       application, which started on the macOS CI runner (run 50315232897)
#   adhoc               as package-ipa.sh signs the Simulator bundle: two codesign passes
#                       without entitlements
#   adhoc-entitlements  the two passes with the entitlements of the device bundle: the
#                       form run 50319061312 started
# The results are evidence for check_simulator_runtime.py and never gate.
signature_probe() {
	local work variant bundle id console pid status timed_out started ran flags found report termination signed
	local reports="$HOME/Library/Logs/DiagnosticReports"
	work="$(mktemp -d "${TMPDIR:-/tmp}/cssource-signature-probe.XXXXXX")" || return 1
	cat > "$work/main.c" <<'EOF'
#include <stdio.h>
#include <unistd.h>
int main(void) {
	printf("signature probe: main() ran\n");
	fflush(stdout);
	sleep(3);
	return 0;
}
EOF
	cat > "$work/get-task-allow.plist" <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
	<key>get-task-allow</key>
	<true/>
</dict>
</plist>
EOF
	: > "$EVIDENCE/signature-probe.txt"
	: > "$EVIDENCE/signature-probe-crash-reports.txt"
	for variant in linker adhoc adhoc-entitlements; do
		id="$BUNDLE_ID.probe.$variant"
		bundle="$work/$variant/SignatureProbe.app"
		console="$EVIDENCE/signature-probe-$variant.txt"
		mkdir -p "$bundle"
		{
			echo "bundle_id=$id"
			echo "--- clang ---"
			xcrun --sdk iphonesimulator clang -target arm64-apple-ios15.0-simulator \
				-o "$bundle/SignatureProbe" "$work/main.c" 2>&1 || echo "clang exit status $?"
		} > "$console"
		if [ ! -f "$bundle/SignatureProbe" ]; then
			echo "probe_variant=$variant probe_error=compile" | tee -a "$EVIDENCE/signature-probe.txt"
			continue
		fi
		cat > "$bundle/Info.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
	<key>CFBundleDevelopmentRegion</key>
	<string>en</string>
	<key>CFBundleExecutable</key>
	<string>SignatureProbe</string>
	<key>CFBundleIdentifier</key>
	<string>$id</string>
	<key>CFBundleInfoDictionaryVersion</key>
	<string>6.0</string>
	<key>CFBundleName</key>
	<string>SignatureProbe</string>
	<key>CFBundlePackageType</key>
	<string>APPL</string>
	<key>CFBundleShortVersionString</key>
	<string>1.0</string>
	<key>CFBundleVersion</key>
	<string>1</string>
	<key>CFBundleSupportedPlatforms</key>
	<array>
		<string>iPhoneSimulator</string>
	</array>
	<key>MinimumOSVersion</key>
	<string>15.0</string>
</dict>
</plist>
EOF
		signed=0
		case "$variant" in
			linker) ;;
			adhoc)
				{
					echo "--- codesign, no entitlements ---"
					codesign --force --sign - --timestamp=none "$bundle/SignatureProbe" 2>&1 \
						&& codesign --force --sign - --timestamp=none "$bundle" 2>&1
				} >> "$console" && signed=0 || signed=1
				;;
			adhoc-entitlements)
				{
					echo "--- codesign, get-task-allow ---"
					codesign --force --sign - --timestamp=none --entitlements "$work/get-task-allow.plist" "$bundle/SignatureProbe" 2>&1 \
						&& codesign --force --sign - --timestamp=none --entitlements "$work/get-task-allow.plist" "$bundle" 2>&1
				} >> "$console" && signed=0 || signed=1
				;;
		esac
		{
			echo "--- codesign -d of the main executable ---"
			codesign -dvvv "$bundle/SignatureProbe" 2>&1 || echo "codesign -dvvv exit status $?"
			codesign -d --entitlements - "$bundle/SignatureProbe" 2>&1 || echo "codesign -d --entitlements exit status $?"
		} >> "$console"
		flags="$(grep -o -E 'flags=0x[0-9a-f]+\([^)]*\)' "$console" | sed -n '1p' || true)"
		if [ "$signed" != "0" ]; then
			echo "probe_variant=$variant probe_signature=$flags probe_error=codesign" | tee -a "$EVIDENCE/signature-probe.txt"
			continue
		fi
		xcrun simctl uninstall "$udid" "$id" >/dev/null 2>&1 || true
		if ! xcrun simctl install "$udid" "$bundle" >> "$console" 2>&1; then
			echo "probe_variant=$variant probe_signature=$flags probe_error=install" | tee -a "$EVIDENCE/signature-probe.txt"
			continue
		fi
		echo "--- simctl launch --console ---" >> "$console"
		touch "$EVIDENCE/.probe-$variant"
		xcrun simctl launch --console "$udid" "$id" >> "$console" 2>&1 &
		pid=$!
		started=$SECONDS
		while kill -0 "$pid" 2>/dev/null && [ $((SECONDS - started)) -lt 120 ]; do
			sleep 2
		done
		status=0
		timed_out=no
		if kill -0 "$pid" 2>/dev/null; then
			timed_out=yes
			xcrun simctl terminate "$udid" "$id" >> "$console" 2>&1 || true
			sleep 3
			kill "$pid" 2>/dev/null || true
		fi
		wait "$pid" 2>/dev/null || status=$?
		xcrun simctl uninstall "$udid" "$id" >/dev/null 2>&1 || true
		ran=no
		if grep -q -F "signature probe: main() ran" "$console"; then
			ran=yes
		fi
		# ReportCrash needs a moment for the report of a process the kernel killed.
		found=""
		for _ in 1 2 3 4 5 6; do
			found="$(find "$reports" -type f -newer "$EVIDENCE/.probe-$variant" -name 'SignatureProbe*' 2>/dev/null || true)"
			[ -z "$found" ] || break
			[ "$ran" = "yes" ] && break
			sleep 2
		done
		report="$(printf '%s\n' "$found" | sed -n '1p')"
		termination=none
		if [ -n "$report" ] && [ -f "$report" ]; then
			termination="$(grep -o -E '"termination" : \{[^}]*\}' "$report" 2>/dev/null | tr '\n' ' ' || true)"
			{
				echo "===== $report ====="
				head -n 60 "$report" || echo "head exit status $?"
			} >> "$EVIDENCE/signature-probe-crash-reports.txt"
		fi
		echo "probe_variant=$variant probe_signature=$flags probe_exit=$status probe_stopped_after_120s=$timed_out probe_main_ran=$ran probe_crash=$termination" \
			| tee -a "$EVIDENCE/signature-probe.txt"
	done
	return 0
}
signature_probe || record "signature probe failed"

# The kernel's reason for rejecting a signature goes to the unified log of the host
# (mac_vnode_check_signature, "load code signature error"), not to the log of the device
# that system-log.txt holds. An administrator reads it without sudo; root sees everything,
# so a root copy follows when the first one holds no kernel line at all. The window opens
# at the start of the application, so the log of the probe starts is part of it.
host_predicate='process == "kernel" OR process == "amfid"'
/usr/bin/log show --start "$started_at" --info --style compact --predicate "$host_predicate" \
	> "$EVIDENCE/host-system-log.txt" 2>&1 || record "host log show failed"
if ! grep -q -i 'kernel' "$EVIDENCE/host-system-log.txt"; then
	{
		echo "===== log show as root ====="
		sudo -n /usr/bin/log show --start "$started_at" --info --style compact --predicate "$host_predicate" 2>&1 \
			|| echo "log show as root failed"
	} >> "$EVIDENCE/host-system-log.txt"
fi
record "host signature lines: $(grep -c -i -E 'signature|amfi' "$EVIDENCE/host-system-log.txt" || true)"
grep -i -E 'signature|amfi' "$EVIDENCE/host-system-log.txt" | sed -n '1,40p' || true

xcrun simctl shutdown "$udid" 2>&1 | tee -a "$EVIDENCE/run.txt" || true
trap - EXIT

echo "--- $console (last 60 lines) ---"
tail -n 60 "$console" || true
exit 0
