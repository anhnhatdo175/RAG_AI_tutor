param([Parameter(Mandatory)][string]$Docx, [Parameter(Mandatory)][string]$Pdf)
# Update every field / TOC of $Docx in Microsoft Word, save it, export $Pdf.
# Word.Application on this machine is registered to WPS, so we never create Word by ProgID:
# we start WINWORD.EXE ourselves with the file and pick the document out of the Running Object
# Table by its exact path. Nothing here can attach to another program's documents.
$ErrorActionPreference = 'Stop'
$winword = 'C:\Program Files\Microsoft Office\root\Office16\WINWORD.EXE'
if (Get-Process WINWORD -ErrorAction SilentlyContinue) { throw 'Microsoft Word is already running; leaving it alone.' }

Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
using System.Runtime.InteropServices.ComTypes;
public static class RotFind {
  [DllImport("ole32.dll")] static extern int GetRunningObjectTable(int r, out IRunningObjectTable rot);
  [DllImport("ole32.dll")] static extern int CreateBindCtx(int r, out IBindCtx ctx);
  public static object Find(string path) {
    IRunningObjectTable rot; if (GetRunningObjectTable(0, out rot) != 0) return null;
    IEnumMoniker e; rot.EnumRunning(out e);
    IBindCtx ctx; CreateBindCtx(0, out ctx);
    IMoniker[] m = new IMoniker[1];
    while (e.Next(1, m, IntPtr.Zero) == 0) {
      string name = null;
      try { m[0].GetDisplayName(ctx, null, out name); } catch { continue; }
      if (name != null && string.Equals(name, path, StringComparison.OrdinalIgnoreCase)) {
        object o; rot.GetObject(m[0], out o); return o;
      }
    }
    return null;
  }
}
'@

$full = (Resolve-Path $Docx).Path
$pdfFull = [IO.Path]::GetFullPath($Pdf)
$proc = Start-Process -FilePath $winword -ArgumentList '/q', ('"' + $full + '"') -PassThru -WindowStyle Minimized
"started WINWORD pid $($proc.Id)"
$doc = $null
for ($i = 0; $i -lt 180 -and -not $doc; $i++) {
  Start-Sleep -Milliseconds 500
  if ($proc.HasExited) { throw "WINWORD exited early (code $($proc.ExitCode))" }
  $doc = [RotFind]::Find($full)
}
if (-not $doc) { Stop-Process -Id $proc.Id -Force; throw 'document never appeared in the ROT (Protected View or a dialog?)' }
try {
  $app = $doc.Application
  "attached: $($app.Name) | $($app.Path) | build $($app.Build) | doc $($doc.FullName)"
  if ($app.Name -ne 'Microsoft Word' -or $app.Path -notlike '*Microsoft Office*') { throw 'attached object is not Microsoft Word' }
  $app.DisplayAlerts = 0
  $t0 = Get-Date
  [void]$doc.Fields.Update()
  foreach ($t in $doc.TablesOfContents) { [void]$t.Update() }
  [void]$doc.Repaginate()
  foreach ($t in $doc.TablesOfContents) { [void]$t.UpdatePageNumbers() }
  $bad = $doc.Fields.Update()
  "fields updated in $([int]((Get-Date) - $t0).TotalSeconds) s, first failing field index: $bad, TOCs: $($doc.TablesOfContents.Count)"
  "pages: $($doc.ComputeStatistics(2))"
  $doc.Save()
  $doc.ExportAsFixedFormat($pdfFull, 17, $false, 0, 0, 1, 1, 0, $true, $true, 1, $true, $true, $false)
  "pdf: $pdfFull"
  $doc.Close(0)
} finally {
  try { $app.Quit(0) } catch { "quit: $($_.Exception.Message)" }
  [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($doc)
  if (-not $proc.WaitForExit(30000)) { Stop-Process -Id $proc.Id -Force; "stopped our WINWORD pid $($proc.Id)" }
  else { "WINWORD pid $($proc.Id) exited" }
}
