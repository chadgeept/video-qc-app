# Reads the words on each card with the text reader in Windows, and looks each one up
# in the Windows dictionary. Nothing leaves the computer.
#
#   powershell -ExecutionPolicy Bypass -File read_cards.ps1 <folder>

param([Parameter(Mandatory)][string]$Folder)
$ErrorActionPreference = 'Stop'

Add-Type -AssemblyName System.Runtime.WindowsRuntime
[void][Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
[void][Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
[void][Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType = WindowsRuntime]
$asTask = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | Select-Object -First 1
function Wait-For($operation, $type) {
    $task = $asTask.MakeGenericMethod($type).Invoke($null, @($operation))
    $task.Wait(); $task.Result
}

Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;

[ComImport, Guid("B7C82D61-FBE8-4B47-9B27-6C0D2E0DE0A3"),
 InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface ISpellingError {
    uint StartIndex(); uint Length(); int CorrectiveAction();
    [return: MarshalAs(UnmanagedType.LPWStr)] string Replacement();
}
[ComImport, Guid("803E3BD4-2828-4410-8290-418D1D73C762"),
 InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IEnumSpellingError { [PreserveSig] int Next(out ISpellingError error); }
[ComImport, Guid("00000101-0000-0000-C000-000000000046"),
 InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IEnumString {
    [PreserveSig] int Next(int count, out IntPtr word, IntPtr fetched);
}
[ComImport, Guid("B6FD0B71-E2BC-4653-8D05-F197E412770B"),
 InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface ISpellChecker {
    [return: MarshalAs(UnmanagedType.LPWStr)] string LanguageTag();
    IEnumSpellingError Check([MarshalAs(UnmanagedType.LPWStr)] string text);
    IEnumString Suggest([MarshalAs(UnmanagedType.LPWStr)] string word);
}
[ComImport, Guid("8E018A9D-2415-4677-BF08-794EA61F94BB"),
 InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface ISpellCheckerFactory {
    IntPtr SupportedLanguages();
    int IsSupported([MarshalAs(UnmanagedType.LPWStr)] string language);
    ISpellChecker CreateSpellChecker([MarshalAs(UnmanagedType.LPWStr)] string language);
}
public static class Speller {
    static readonly ISpellChecker checker = ((ISpellCheckerFactory)Activator.CreateInstance(
        Type.GetTypeFromCLSID(new Guid("7AB36653-1796-484B-BDFA-E74F1DB7C1DC"))))
        .CreateSpellChecker("en-US");
    public static bool Wrong(string word) {
        ISpellingError error;
        return checker.Check(word).Next(out error) == 0 && error != null;
    }
    public static string Suggest(string word) {
        IntPtr first;
        if (checker.Suggest(word).Next(1, out first, IntPtr.Zero) != 0) return "";
        string text = Marshal.PtrToStringUni(first);
        Marshal.FreeCoTaskMem(first);
        return text;
    }
}
'@

$reader = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
$cards = foreach ($picture in Get-ChildItem $Folder -Filter 'card*.png' | Sort-Object Name) {
    $file = Wait-For ([Windows.Storage.StorageFile]::GetFileFromPathAsync($picture.FullName)) ([Windows.Storage.StorageFile])
    $stream = Wait-For ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
    $decoder = Wait-For ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $bitmap = Wait-For ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
    $read = Wait-For ($reader.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
    $stream.Dispose()
    $lines = foreach ($line in $read.Lines) { $line.Text }
    $wrong = foreach ($word in $read.Lines.Words) {
        $bare = $word.Text.Trim('.,:;!?"()[]'.ToCharArray())
        # The dictionary accepts anything in all capitals, so look up "Chaptr" instead.
        if ($bare.Length -gt 1 -and $bare -ceq $bare.ToUpper()) {
            $bare = $bare.Substring(0, 1) + $bare.Substring(1).ToLower()
        }
        if ($bare -and [Speller]::Wrong($bare)) {
            # Where its middle is, from 0 to 1, so every size of picture compares.
            $box = $word.BoundingRect
            $better = [Speller]::Suggest($bare)
            # The dictionary only accepts names with a capital, so "donnell" is wrong.
            $everyday = $better -and -not [Speller]::Wrong($better.ToLower())
            [pscustomobject]@{ word = $bare; suggestion = $better; everyday = $everyday
                x = [math]::Round(($box.X + $box.Width / 2) / $bitmap.PixelWidth, 4)
                y = [math]::Round(($box.Y + $box.Height / 2) / $bitmap.PixelHeight, 4) }
        }
    }
    [pscustomobject]@{ card = $picture.Name; lines = @($lines); wrong = @($wrong) }
}
ConvertTo-Json @($cards) -Depth 5 | Out-File (Join-Path $Folder 'read.json') -Encoding utf8
