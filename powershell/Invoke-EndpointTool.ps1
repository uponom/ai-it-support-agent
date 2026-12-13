#Requires -Version 7.4
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
[Console]::InputEncoding = [System.Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)

try {
    Import-Module (Join-Path $PSScriptRoot 'EndpointTools.psm1')
    $request = [Console]::In.ReadToEnd() | ConvertFrom-Json -AsHashtable
    switch -CaseSensitive ($request['operation']) {
        'list_my_devices' { $data = @(Get-AssignedDevices -OwnerId $request['owner_id']) }
        'get_device_compliance' { $data = Get-DeviceCompliance -DeviceId $request['device_id'] }
        'get_encryption_status' { $data = Get-EncryptionStatus -DeviceId $request['device_id'] }
        default {
            [Console]::WriteLine('{"error":"unknown_operation"}')
            exit 1
        }
    }
    [Console]::WriteLine((ConvertTo-Json -InputObject @{data = $data} -Depth 6 -Compress))
} catch [System.Management.Automation.ParameterBindingException] {
    [Console]::WriteLine('{"error":"invalid_arguments"}')
    exit 1
} catch {
    [Console]::WriteLine('{"error":"service_unavailable"}')
    exit 1
}
