param([string]$Video,[string]$Seconds,[string]$OutputFile,[int]$TimeoutSeconds)
$ErrorActionPreference='Stop'
$info=[Diagnostics.ProcessStartInfo]::new()
$info.FileName=(Get-Command ffmpeg.exe).Source
$info.UseShellExecute=$false
$info.CreateNoWindow=$true
foreach($arg in @('-nostdin','-v','error','-threads','2','-ss',$Seconds,'-i',$Video,'-map','0:v:0','-an','-sn','-frames:v','1','-threads','1','-n',$OutputFile)){
    $info.ArgumentList.Add($arg)
}
$proc=[Diagnostics.Process]::Start($info)
try {
    if(!$proc.WaitForExit($TimeoutSeconds*1000)){
        $proc.Kill($true)
        $proc.WaitForExit()
        throw "Timed out at $Seconds"
    }
    exit $proc.ExitCode
} finally { $proc.Dispose() }
