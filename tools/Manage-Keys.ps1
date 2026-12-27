param(
    [Parameter(Mandatory=$true)]
    [ValidateSet('Set','List','Check','Remove')]
    [string]$Action,
    [int]$Slot = 1,
    [string]$Key = '',
    [string]$Label = '',
    [string]$TargetModel = 'gpt-image-2.6-sunburst'
)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Security

$vaultDir = Join-Path $env:LOCALAPPDATA 'DaoGameImageApi'
$vaultPath = Join-Path $vaultDir 'keys.dpapi.json'
New-Item -ItemType Directory -Force -Path $vaultDir | Out-Null

function Load-Vault {
    if (-not (Test-Path $vaultPath)) {
        return [ordered]@{ schema_version = 1; default_model = 'gpt-image-2.6-sunburst'; default_quality = 'max'; slots = [ordered]@{} }
    }
    $raw = Get-Content -Raw -Encoding UTF8 $vaultPath | ConvertFrom-Json
    $slots = [ordered]@{}
    if ($raw.slots) {
        foreach ($prop in ($raw.slots.PSObject.Properties | Sort-Object { [int]$_.Name })) {
            $slots[$prop.Name] = [ordered]@{
                label = $prop.Value.label
                masked = $prop.Value.masked
                dpapi_b64 = $prop.Value.dpapi_b64
                updated_utc = $prop.Value.updated_utc
            }
        }
    }
    return [ordered]@{
        schema_version = 1
        default_model = 'gpt-image-2.6-sunburst'
        default_quality = 'max'
        slots = $slots
    }
}

function Save-Vault($vault) {
    $vault | ConvertTo-Json -Depth 6 | Set-Content -Encoding UTF8 -Path $vaultPath
}

function Protect-Secret([string]$plain) {
    $bytes = [System.Text.Encoding]::UTF8.GetBytes($plain)
    $enc = [System.Security.Cryptography.ProtectedData]::Protect($bytes, $null, [System.Security.Cryptography.DataProtectionScope]::CurrentUser)
    return [Convert]::ToBase64String($enc)
}

function Unprotect-Secret([string]$b64) {
    $enc = [Convert]::FromBase64String($b64)
    $dec = [System.Security.Cryptography.ProtectedData]::Unprotect($enc, $null, [System.Security.Cryptography.DataProtectionScope]::CurrentUser)
    return [System.Text.Encoding]::UTF8.GetString($dec)
}

function Mask-Key([string]$k) {
    if ($k.Length -le 12) { return '***' }
    return $k.Substring(0, 8) + '...' + $k.Substring($k.Length - 4)
}

$vault = Load-Vault

switch ($Action) {
    'Set' {
        if ([string]::IsNullOrWhiteSpace($Key)) {
            $sec = Read-Host "Enter OpenAI API Key for Slot $Slot" -AsSecureString
            $bstr = [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec)
            try { $Key = [System.Runtime.InteropServices.Marshal]::PtrToStringAuto($bstr) } finally { [System.Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
        }
        $Key = $Key.Trim()
        if ([string]::IsNullOrWhiteSpace($Key)) { throw 'API key cannot be empty.' }
        $slotKey = [string]$Slot
        $vault.slots[$slotKey] = [ordered]@{
            label = if ($Label) { $Label } else { "account-$Slot" }
            masked = (Mask-Key $Key)
            dpapi_b64 = (Protect-Secret $Key)
            updated_utc = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')
        }
        Save-Vault $vault
        [ordered]@{
            ok = $true
            action = 'Set'
            slot = $Slot
            label = $vault.slots[$slotKey].label
            masked = $vault.slots[$slotKey].masked
            vault_path = $vaultPath
            default_model = $vault.default_model
            default_quality = $vault.default_quality
        } | ConvertTo-Json -Depth 4
    }
    'Remove' {
        $slotKey = [string]$Slot
        $removed = $false
        if ($vault.slots.Contains($slotKey)) {
            $vault.slots.Remove($slotKey)
            Save-Vault $vault
            $removed = $true
        }
        [ordered]@{ ok = $true; action = 'Remove'; slot = $Slot; removed = $removed } | ConvertTo-Json
    }
    'List' {
        $items = @()
        foreach ($k in $vault.slots.Keys) {
            $s = $vault.slots[$k]
            $items += [ordered]@{
                slot = [int]$k
                label = $s.label
                masked = $s.masked
                updated_utc = $s.updated_utc
            }
        }
        [ordered]@{
            vault_path = $vaultPath
            default_model = $vault.default_model
            default_quality = $vault.default_quality
            configured_slots = $items
        } | ConvertTo-Json -Depth 4
    }
    'Check' {
        $results = @()
        $keysToTest = if ($PSBoundParameters.ContainsKey('Slot')) { @([string]$Slot) } else { @($vault.slots.Keys) }
        foreach ($k in $keysToTest) {
            if (-not $vault.slots.Contains($k)) {
                $results += [ordered]@{ slot = [int]$k; configured = $false; valid = $false; error = 'slot_not_configured' }
                continue
            }
            $s = $vault.slots[$k]
            $plain = Unprotect-Secret $s.dpapi_b64
            try {
                $resp = Invoke-RestMethod -Uri 'https://api.openai.com/v1/models' -Headers @{ Authorization = "Bearer $plain" } -TimeoutSec 15
                $ids = @($resp.data | ForEach-Object { $_.id })
                $hasTarget = $ids -contains $TargetModel
                $results += [ordered]@{
                    slot = [int]$k
                    label = $s.label
                    masked = $s.masked
                    valid = $true
                    target_model = $TargetModel
                    target_model_available = $hasTarget
                }
            } catch {
                $results += [ordered]@{
                    slot = [int]$k
                    label = $s.label
                    masked = $s.masked
                    valid = $false
                    target_model = $TargetModel
                    error = $_.Exception.Message
                }
            }
        }
        [ordered]@{
            vault_path = $vaultPath
            default_model = $vault.default_model
            default_quality = $vault.default_quality
            checks = $results
        } | ConvertTo-Json -Depth 5
    }
}
