Set-StrictMode -Version Latest

function Get-MockEndpointRecords {
    $root = Join-Path (Split-Path -Parent $PSScriptRoot) 'mock-data'
    foreach ($relativePath in @('jamf/devices.json', 'intune/devices.json')) {
        Get-Content -LiteralPath (Join-Path $root $relativePath) -Encoding utf8 -Raw |
            ConvertFrom-Json
    }
}

function Get-AssignedDevices {
    param([Parameter(Mandatory)][ValidatePattern('^[a-z]{2,20}$')][string]$OwnerId)

    @(Get-MockEndpointRecords | Where-Object owner_id -CEQ $OwnerId |
        Select-Object device_id, name, platform)
}

function Get-DeviceCompliance {
    param([Parameter(Mandatory)][ValidatePattern('^(mac|win)-[0-9]{4}$')][string]$DeviceId)

    Get-MockEndpointRecords | Where-Object device_id -CEQ $DeviceId |
        Select-Object device_id, owner_id, platform, os_version, compliance_status, reason, required_update
}

function Get-EncryptionStatus {
    param([Parameter(Mandatory)][ValidatePattern('^(mac|win)-[0-9]{4}$')][string]$DeviceId)

    Get-MockEndpointRecords | Where-Object device_id -CEQ $DeviceId |
        Select-Object device_id, owner_id, platform, encryption_status
}

Export-ModuleMember -Function Get-AssignedDevices, Get-DeviceCompliance, Get-EncryptionStatus
