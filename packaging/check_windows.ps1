# Checks the finished zip the way a student would use it: unzip it, open it with
# Python and FFmpeg hidden, and make sure it finds problems we put in on purpose.
#
#   powershell -ExecutionPolicy Bypass -File packaging\check_windows.ps1 [-Zip file]
#
# Without -Zip it checks the newest zip in video-qc-builds, in your home folder. It
# starts by saying which file it checks, so a pass can't be for the wrong one.
#
# Needs an FFmpeg with x264 and x265 on this PC, only to make the test videos.
param([string]$Zip = (Get-ChildItem "$HOME\video-qc-builds\*.zip" |
    Sort-Object LastWriteTime | Select-Object -Last 1).FullName, [string]$Log)

$ErrorActionPreference = 'Stop'

# The app's windows would keep jumping in front of whatever you are doing. So start
# this script again on a desktop of its own, which is never shown, and wait for it.
if (-not $Log) {
    Add-Type -TypeDefinition @'
using System;
using System.ComponentModel;
using System.Runtime.InteropServices;
using System.Text;

public static class HiddenDesktop {
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    struct StartupInfo {
        public int size; public string reserved, desktop, title;
        public int x, y, width, height, columns, rows, fill, flags;
        public short show, reserved2; public IntPtr reserved3, input, output, error;
    }
    [StructLayout(LayoutKind.Sequential)]
    struct ProcessInfo { public IntPtr process, thread; public int processId, threadId; }

    [DllImport("user32", CharSet = CharSet.Unicode, SetLastError = true)]
    static extern IntPtr CreateDesktop(string name, IntPtr device, IntPtr mode,
        int flags, uint access, IntPtr security);
    [DllImport("user32")] static extern bool CloseDesktop(IntPtr desktop);
    [DllImport("kernel32", CharSet = CharSet.Unicode, SetLastError = true)]
    static extern bool CreateProcess(string app, StringBuilder command, IntPtr a,
        IntPtr b, bool inherit, uint flags, IntPtr environment, string folder,
        ref StartupInfo start, out ProcessInfo made);
    [DllImport("kernel32")] static extern uint WaitForSingleObject(IntPtr h, uint ms);
    [DllImport("kernel32")] static extern bool GetExitCodeProcess(IntPtr h, out int code);
    [DllImport("kernel32")] static extern bool CloseHandle(IntPtr h);

    public static int Run(string command) {
        const uint AllAccess = 0x10000000, NoConsoleWindow = 0x08000000;
        string name = "video-qc-check-" + Guid.NewGuid().ToString("N");
        IntPtr desktop = CreateDesktop(name, IntPtr.Zero, IntPtr.Zero, 0, AllAccess,
            IntPtr.Zero);
        if (desktop == IntPtr.Zero) throw new Win32Exception();
        try {
            var start = new StartupInfo { desktop = name };
            start.size = Marshal.SizeOf(start);
            ProcessInfo made;
            if (!CreateProcess(null, new StringBuilder(command), IntPtr.Zero,
                    IntPtr.Zero, false, NoConsoleWindow, IntPtr.Zero, null, ref start,
                    out made))
                throw new Win32Exception();
            WaitForSingleObject(made.process, 0xFFFFFFFF);
            int code;
            GetExitCodeProcess(made.process, out code);
            CloseHandle(made.thread);
            CloseHandle(made.process);
            return code;
        } finally { CloseDesktop(desktop); }
    }
}
'@
    $Log = [IO.Path]::GetTempFileName()
    try {
        $code = [HiddenDesktop]::Run("powershell -NoProfile -ExecutionPolicy Bypass " +
            "-File `"$PSCommandPath`" -Zip `"$Zip`" -Log `"$Log`"")
        Get-Content $Log
    } finally {
        Remove-Item $Log
    }
    exit $code
}
trap { "FAILED  $_" | Add-Content $Log; exit 1 }

Add-Type -AssemblyName System.IO.Compression.FileSystem, UIAutomationClient, UIAutomationTypes

if (-not $Zip -or -not (Test-Path $Zip)) { throw "There is no zip to check: '$Zip'" }
"Checking $Zip" | Add-Content $Log
"SHA-256 $((Get-FileHash $Zip -Algorithm SHA256).Hash.ToLower())" | Add-Content $Log

# A space and an accent, because real folder names have them.
$folder = Join-Path $env:TEMP "video qc caf$([char]233) $PID"
$oldPath = $env:PATH
$apps = @()
$failed = $false
try {
    [IO.Compression.ZipFile]::ExtractToDirectory($Zip, $folder)
    $version = (Get-Item "$folder\Video QC\Video QC.exe").VersionInfo.ProductVersion
    "Version $(if ($version) { $version } else { 'not written in the program' })" |
        Add-Content $Log
    # Qt's Virtual Keyboard is only free under the GPL. OpenSSL isn't needed, and a
    # copy of it would come from whatever PC made the build.
    $unwanted = @(Get-ChildItem "$folder\Video QC" -Recurse -File |
        Where-Object { $_.Name -match 'VirtualKeyboard|^libssl|^libcrypto|qopensslbackend' })
    if ($unwanted) {
        $failed = $true
        "FAILED  nothing we can't share: $($unwanted.Name -join ', ') inside" |
            Add-Content $Log
    } else {
        "ok      nothing we can't share" | Add-Content $Log
    }
    [IO.File]::WriteAllText("$folder\test.videoqc",
        '{"format": 1, "name": "Test", "longest": "0:02", "needs_sound": true}')

    # The kinds of video that students and editors export most.
    $kinds = @{ 'h264.mp4' = 'libx264'; 'hevc.mp4' = 'libx265'; 'prores.mov' = 'prores_ks' }
    $ErrorActionPreference = 'Continue'  # x265 prints notes that aren't errors
    foreach ($name in $kinds.Keys) {
        & ffmpeg -nostdin -v error -f lavfi -i 'testsrc2=s=1280x720:r=30:d=4' -f lavfi -i "sine=d=4,volume=0:enable='between(t,2,3.5)'" `
            -vf "drawbox=c=black:t=fill:enable='eq(n,45)',format=yuv420p" `
            -c:v $kinds[$name] "$folder\$name" 2>$null
        if ($LASTEXITCODE -ne 0) { throw "Could not make $name" }
    }
    $ErrorActionPreference = 'Stop'

    $env:PATH = "$env:SystemRoot\System32;$env:SystemRoot"
    $apps = foreach ($name in $kinds.Keys) {
        $app = Start-Process "$folder\Video QC\Video QC.exe" -PassThru `
            -ArgumentList "`"$folder\test.videoqc`"", "`"$folder\$name`""
        $null = $app.Handle  # without this, Windows forgets the exit code
        [pscustomobject]@{ Name = $name; Process = $app }
    }

    $expected = '3 things to look at', "The length doesn't match",
        'Black flash, 0:01', 'No sound, 0:02'
    foreach ($app in $apps) {
        $deadline = (Get-Date).AddSeconds(40)
        do {
            Start-Sleep -Milliseconds 300
            $words = @()
            $app.Process.Refresh()
            if (-not $app.Process.HasExited -and $app.Process.MainWindowHandle -ne 0) {
                $window = [Windows.Automation.AutomationElement]::FromHandle(
                    $app.Process.MainWindowHandle)
                $words = @($window.FindAll('Descendants',
                    [Windows.Automation.Condition]::TrueCondition) |
                    ForEach-Object { $_.Current.Name })
            }
            $missing = @($expected | Where-Object { $words -notcontains $_ })
        } while ($missing -and -not $app.Process.HasExited -and (Get-Date) -lt $deadline)
        if ($app.Process.HasExited) {
            $failed = $true
            # 0 means that its window was closed the normal way. Anything else is a crash.
            "FAILED  $($app.Name): the app closed early, with exit code $($app.Process.ExitCode)" |
                Add-Content $Log
        } elseif ($missing) {
            $failed = $true
            "FAILED  $($app.Name): did not show $($missing -join '; ')" | Add-Content $Log
        } else {
            # Press Play, and wait for it to reach the end.
            $named = New-Object Windows.Automation.PropertyCondition(
                [Windows.Automation.AutomationElement]::NameProperty, 'Play')
            $window.FindFirst('Descendants', $named).GetCurrentPattern(
                [Windows.Automation.InvokePattern]::Pattern).Invoke()
            $deadline = (Get-Date).AddSeconds(15)
            do {
                Start-Sleep -Milliseconds 300
                $played = @($window.FindAll('Descendants',
                    [Windows.Automation.Condition]::TrueCondition) |
                    ForEach-Object { $_.Current.Name }) -contains '0:04 of 0:04'
            } until ($played -or (Get-Date) -gt $deadline)
            if ($played) {
                "ok      $($app.Name)" | Add-Content $Log
            } else {
                $failed = $true
                "FAILED  $($app.Name): did not play to the end" | Add-Content $Log
            }
        }
    }

    # What a teacher does: check a whole folder, then save the report.
    $class = "$folder\Period 3"
    $null = New-Item -ItemType Directory $class
    Copy-Item "$folder\h264.mp4" "$class\Ana.mp4"
    [IO.File]::WriteAllText("$class\Ben.mp4", 'This is not a video')
    $teacher = Start-Process "$folder\Video QC\Video QC.exe" -PassThru -ArgumentList `
        '--self-check', "`"$folder\class.txt`"", "`"$folder\test.videoqc`"", "`"$class`""
    if (-not $teacher.WaitForExit(90000)) { $teacher.Kill() }
    $saved = if (Test-Path "$folder\class.html") {
        [IO.File]::ReadAllText("$folder\class.html") } else { '' }
    $missing = @('Video check: Period 3', 'Ana.mp4', 'Black flash', 'No sound', 'Ben.mp4' |
        Where-Object { -not $saved.Contains($_) })
    if ($missing) {
        $failed = $true
        "FAILED  folder and saved report: missing $($missing -join '; ')" | Add-Content $Log
    } else {
        "ok      folder and saved report" | Add-Content $Log
    }
} finally {
    $env:PATH = $oldPath
    foreach ($app in $apps) {
        if (-not $app.Process.HasExited) {
            [void]$app.Process.CloseMainWindow()
            if (-not $app.Process.WaitForExit(5000)) { $app.Process.Kill() }
        }
    }
    Start-Sleep -Milliseconds 500
    if (Test-Path $folder) { Remove-Item -Recurse -Force $folder }
}
if ($failed) { exit 1 }
