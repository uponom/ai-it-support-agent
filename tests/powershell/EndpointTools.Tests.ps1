BeforeAll {
    $project = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
    Import-Module (Join-Path $project 'powershell/EndpointTools.psm1') -Force
}

Describe 'Fictional endpoint inventory' {
    It 'lists only the assigned devices, using a projected shape' {
        $devices = @(Get-AssignedDevices -OwnerId 'ava')
        $devices.Count | Should -Be 1
        $devices[0].device_id | Should -Be 'mac-1042'
        @($devices[0].PSObject.Properties.Name) | Should -Not -Contain 'owner_id'
    }

    It 'reports Jamf and Intune diagnostics' {
        (Get-DeviceCompliance -DeviceId 'mac-1042').required_update | Should -Be 'macOS 15.7.3'
        (Get-DeviceCompliance -DeviceId 'win-2042').reason | Should -Match 'BitLocker'
    }

    It 'returns encryption status with only approved fields' {
        $record = Get-EncryptionStatus -DeviceId 'mac-1042'
        $record.encryption_status | Should -Be 'FileVault enabled'
        @($record.PSObject.Properties.Name) | Should -HaveCount 4
    }

    It 'returns no record for an unknown valid ID' {
        @(Get-DeviceCompliance -DeviceId 'mac-9000').Count | Should -Be 0
    }

    It 'rejects malformed identifiers' {
        { Get-DeviceCompliance -DeviceId 'mac invalid' } | Should -Throw
        { Get-AssignedDevices -OwnerId 'a@example.com' } | Should -Throw
    }
}
