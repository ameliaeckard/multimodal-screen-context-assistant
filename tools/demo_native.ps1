# Local-only synthetic form using standard Windows Forms controls.
param([ValidateSet("valid", "directory", "missing", "format", "disabled")][string]$Scenario = "valid")
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[System.Windows.Forms.Application]::EnableVisualStyles()
$form = New-Object System.Windows.Forms.Form
$form.Text = "Controlled configuration demonstration"
$form.Size = New-Object System.Drawing.Size(680,570)
$form.StartPosition = "CenterScreen"
$form.AutoScroll = $true
$events = New-Object System.Collections.ArrayList
function New-Label($text,$x,$y,$w=580) {
    $c = New-Object System.Windows.Forms.Label
    $c.Text=$text; $c.Location=New-Object System.Drawing.Point($x,$y)
    $c.Size=New-Object System.Drawing.Size($w,24); $form.Controls.Add($c)
    return $c
}
function New-Field($name,$x,$y,$value) {
    $c = New-Object System.Windows.Forms.TextBox
    $c.AccessibleName=$name; $c.Name=$name
    $c.Location=New-Object System.Drawing.Point($x,$y)
    $c.Width=430; $c.Text=$value; $form.Controls.Add($c)
    return $c
}
function New-DemoButton($name,$x,$y,$w=200) {
    $c=New-Object System.Windows.Forms.Button
    $c.Text=$name; $c.AccessibleName=$name
    $c.Location=New-Object System.Drawing.Point($x,$y)
    $c.Size=New-Object System.Drawing.Size($w,35); $form.Controls.Add($c)
    return $c
}
$null=New-Label "Local synthetic settings; no system changes or network requests." 20 15
$null=New-Label "Project name (required)" 20 52
$project=New-Field "Project name" 20 76 "Demo project"
$null=New-Label "Output directory (valid: demo:/output)" 20 108
$directory=New-Field "Output directory" 20 132 "demo:/output"
$null=New-Label "Batch size (integer 1 to 100)" 20 164
$batch=New-Field "Batch size" 20 188 "10"
$enabled=New-Object System.Windows.Forms.CheckBox
$enabled.Text="Enable configuration"; $enabled.AccessibleName="Enable configuration"
$enabled.Location=New-Object System.Drawing.Point(20,222); $enabled.Width=240
$enabled.Checked=$true; $form.Controls.Add($enabled)
$basic=New-Object System.Windows.Forms.RadioButton
$basic.Text="Basic";$basic.AccessibleName="Basic mode";$basic.Checked=$true
$basic.Location=New-Object System.Drawing.Point(300,222);$form.Controls.Add($basic)
$advanced=New-Object System.Windows.Forms.RadioButton
$advanced.Text="Advanced";$advanced.AccessibleName="Advanced mode"
$advanced.Location=New-Object System.Drawing.Point(410,222);$form.Controls.Add($advanced)
$state=New-Label "READY" 20 258
$state.AutoSize=$false; $state.Height=52; $state.AccessibleName="Configuration status"
function Validate-Demo($action) {
    $errors=@()
    if ([string]::IsNullOrWhiteSpace($project.Text)) { $errors+="Project name is required." }
    if ($directory.Text.Trim() -ne "demo:/output") { $errors+="Invalid directory. Use demo:/output." }
    $number=0
    if ((-not [int]::TryParse($batch.Text,[ref]$number)) -or $number -lt 1 -or $number -gt 100) { $errors+="Batch size must be 1 to 100." }
    if (-not $enabled.Checked) { $errors+="Configuration is disabled." }
    $valid=$errors.Count -eq 0
    if ($valid) { $state.Text="READY: configuration is valid."; $state.ForeColor=[System.Drawing.Color]::DarkGreen }
    else { $state.Text="VALIDATION ERROR: "+($errors -join " "); $state.ForeColor=[System.Drawing.Color]::DarkRed }
    if ($events.Count -ge 2000) { $events.RemoveAt(0) }
    [void]$events.Add(@{time=[DateTime]::UtcNow.ToString("o");action=$action;valid=$valid;error_count=$errors.Count})
}
function Set-DemoScenario($name) {
    $project.Text="Demo project";$directory.Text="demo:/output";$batch.Text="10";$enabled.Checked=$true
    switch($name) {
        "directory" {$directory.Text="invalid"}
        "missing" {$project.Text=""}
        "format" {$batch.Text="abc"}
        "disabled" {$enabled.Checked=$false}
    }
    Validate-Demo ("scenario:"+$name)
}
$project.Add_TextChanged({Validate-Demo "changed:project"})
$directory.Add_TextChanged({Validate-Demo "changed:directory"})
$batch.Add_TextChanged({Validate-Demo "changed:batch"})
$enabled.Add_CheckedChanged({Validate-Demo "changed:enabled"})
$basic.Add_CheckedChanged({Validate-Demo "changed:mode"})
$advanced.Add_CheckedChanged({Validate-Demo "changed:mode"})
$apply=New-DemoButton "Validate configuration" 20 320; $apply.Add_Click({Validate-Demo "validate"})
$valid=New-DemoButton "Load valid example" 230 320; $valid.Add_Click({Set-DemoScenario "valid"})
$bad=New-DemoButton "Reproduce directory error" 20 362; $bad.Add_Click({Set-DemoScenario "directory"})
$missing=New-DemoButton "Reproduce missing field" 230 362; $missing.Add_Click({Set-DemoScenario "missing"})
$format=New-DemoButton "Reproduce invalid number" 20 404; $format.Add_Click({Set-DemoScenario "format"})
$disabled=New-DemoButton "Reproduce disabled" 230 404; $disabled.Add_Click({Set-DemoScenario "disabled"})
$export=New-DemoButton "Export synthetic log" 20 446; $export.Add_Click({
    $dialog=New-Object System.Windows.Forms.SaveFileDialog
    $dialog.Filter="JSON files (*.json)|*.json";$dialog.FileName="iris-demo-events.json"
    if ($dialog.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) {
        @{synthetic_demo=$true;events=@($events)} | ConvertTo-Json -Depth 5 | Set-Content -Encoding UTF8 -LiteralPath $dialog.FileName
    }
    $dialog.Dispose()
})
Set-DemoScenario $Scenario
[void]$form.ShowDialog()
$form.Dispose()
