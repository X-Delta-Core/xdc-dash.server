# XDC Control - (c) 2026 X Delta Core - XDC-SIG:e048dc7b4021f007 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
<#
.SYNOPSIS
  Cria no Hyper-V uma VM Ubuntu Server para testar o XDC Control em Linux de verdade (systemd, Nginx, UFW, certbot, Docker).

.DESCRIPTION
  Executar num PowerShell COMO ADMINISTRADOR (ou com a conta no grupo "Hyper-V Administrators").
    .\scripts\dev-vm.ps1                 cria a VM, descarrega o Ubuntu Server 24.04 LTS e abre a consola para instalares
    .\scripts\dev-vm.ps1 -Finish         depois de instalar: ejeta o ISO e mostra o IP da VM na rede
    .\scripts\dev-vm.ps1 -Ip             só procura o IP da VM
    .\scripts\dev-vm.ps1 -Remove         apaga a VM e o disco (mantém o ISO)

  A VM usa um comutador EXTERNO ligado à placa de rede física: recebe um IP da tua rede (DHCP) e fica acessível de
  qualquer máquina da rede, não só deste computador. Ao criar o comutador a ligação de rede perde-se uns segundos.
#>
[CmdletBinding()]
param(
    [string]$Name = 'xdc-test', [int]$MemoryGB = 2, [int]$DiskGB = 24, [int]$Cpus = 2,
    [string]$SwitchName = 'xdc-external', [string]$IsoDir = (Join-Path $env:USERPROFILE 'Downloads'),
    [switch]$Finish, [switch]$Ip, [switch]$Remove
)
$ErrorActionPreference = 'Stop'

function Say($m) { Write-Host "▸ $m" -ForegroundColor Cyan }
function Ok($m) { Write-Host "✓ $m" -ForegroundColor Green }
try { Get-VMHost | Out-Null } catch { throw 'Sem permissão no Hyper-V. Abre o PowerShell como Administrador (ou termina sessão no Windows depois de te adicionares ao grupo Hyper-V Administrators).' }

function Find-VmIp {
    $vm = Get-VM -Name $Name
    $mac = (($vm | Get-VMNetworkAdapter).MacAddress -replace '(..)(?!$)', '$1-')
    $known = ($vm | Get-VMNetworkAdapter).IPAddresses | Where-Object { $_ -match '^\d+\.\d+\.\d+\.\d+$' }
    if ($known) { return $known[0] }
    $host4 = Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.InterfaceAlias -like "vEthernet ($SwitchName*" -or $_.InterfaceAlias -eq 'Ethernet' } | Select-Object -First 1
    if (-not $host4) { return $null }
    $prefix = ($host4.IPAddress -split '\.')[0..2] -join '.'
    $pings = 1..254 | ForEach-Object { (New-Object Net.NetworkInformation.Ping).SendPingAsync("$prefix.$_", 300) }
    try { [Threading.Tasks.Task]::WaitAll($pings, 6000) | Out-Null } catch { }
    (Get-NetNeighbor -AddressFamily IPv4 | Where-Object { $_.LinkLayerAddress -eq $mac -and $_.State -ne 'Unreachable' } | Select-Object -First 1).IPAddress
}

if ($Remove) {
    if (Get-VM -Name $Name -ErrorAction SilentlyContinue) { Stop-VM -Name $Name -TurnOff -Force -ErrorAction SilentlyContinue; Remove-VM -Name $Name -Force }
    Remove-Item (Join-Path (Get-VMHost).VirtualHardDiskPath "$Name.vhdx") -Force -ErrorAction SilentlyContinue
    Ok "VM $Name removida."; return
}
if ($Ip) { $addr = Find-VmIp; if ($addr) { Ok "IP da VM: $addr" } else { Write-Host 'IP ainda não encontrado (a VM tem de estar ligada e instalada).' -ForegroundColor Yellow }; return }
if ($Finish) {
    Get-VMDvdDrive -VMName $Name | Set-VMDvdDrive -Path $null
    Set-VMFirmware -VMName $Name -FirstBootDevice (Get-VMHardDiskDrive -VMName $Name)
    Restart-VM -Name $Name -Force
    Say 'A aguardar que a VM arranque e peça um IP…'
    $addr = $null; for ($i = 0; $i -lt 18 -and -not $addr; $i++) { Start-Sleep 10; $addr = Find-VmIp }
    if ($addr) { Ok "VM pronta em $addr   →   ssh <utilizador>@$addr" } else { Write-Host 'IP não encontrado. Na consola da VM corre: hostname -I' -ForegroundColor Yellow }
    return
}

# ---------------------------------------------------------------- ISO (verificado por SHA-256)
$sums = [Text.Encoding]::UTF8.GetString((Invoke-WebRequest 'https://releases.ubuntu.com/24.04/SHA256SUMS' -UseBasicParsing).Content)
$m = [regex]::Match($sums, '(?m)^([0-9a-f]{64})\s+\*?(ubuntu-[\d.]+-live-server-amd64\.iso)\s*$')
if (-not $m.Success) { throw 'Não encontrei o ISO do Ubuntu Server 24.04 em releases.ubuntu.com.' }
$iso = Join-Path $IsoDir $m.Groups[2].Value
if (-not (Test-Path $iso)) {
    Say "A descarregar $($m.Groups[2].Value) (cerca de 3 GB) de releases.ubuntu.com…"
    $ProgressPreference = 'SilentlyContinue'
    Invoke-WebRequest "https://releases.ubuntu.com/24.04/$($m.Groups[2].Value)" -OutFile $iso
}
Say 'A verificar a integridade (SHA-256)…'
if ((Get-FileHash $iso -Algorithm SHA256).Hash.ToLower() -ne $m.Groups[1].Value) { Remove-Item $iso -Force; throw 'O ISO descarregado não corresponde ao SHA-256 oficial e foi apagado. Corre o script outra vez.' }
Ok 'ISO verificado.'

# ---------------------------------------------------------------- rede: comutador externo na placa física ligada
if (-not (Get-VMSwitch -Name $SwitchName -ErrorAction SilentlyContinue)) {
    $nic = Get-NetAdapter -Physical | Where-Object Status -eq 'Up' | Sort-Object { $_.PhysicalMediaType -notmatch '802.3' } | Select-Object -First 1
    if (-not $nic) { throw 'Nenhuma placa de rede física ligada.' }
    Say "A criar o comutador externo «$SwitchName» sobre «$($nic.Name)» (a rede cai uns segundos)…"
    New-VMSwitch -Name $SwitchName -NetAdapterName $nic.Name -AllowManagementOS $true | Out-Null
}

# ---------------------------------------------------------------- VM geração 2 com Secure Boot para Linux
if (-not (Get-VM -Name $Name -ErrorAction SilentlyContinue)) {
    $vhd = Join-Path (Get-VMHost).VirtualHardDiskPath "$Name.vhdx"
    Say "A criar a VM $Name ($Cpus vCPU, $MemoryGB GB de RAM, disco de $DiskGB GB)…"
    New-VM -Name $Name -Generation 2 -MemoryStartupBytes ($MemoryGB * 1GB) -NewVHDPath $vhd -NewVHDSizeBytes ($DiskGB * 1GB) -SwitchName $SwitchName | Out-Null
} else { Say "A VM $Name já existe: a retomar a configuração." }
Set-VM -Name $Name -ProcessorCount $Cpus -AutomaticCheckpointsEnabled $false -CheckpointType Disabled
Set-VMFirmware -VMName $Name -EnableSecureBoot On -SecureBootTemplate 'MicrosoftUEFICertificateAuthority'
if (-not (Get-VMDvdDrive -VMName $Name)) { Add-VMDvdDrive -VMName $Name -Path $iso } else { Get-VMDvdDrive -VMName $Name | Set-VMDvdDrive -Path $iso }
Set-VMFirmware -VMName $Name -FirstBootDevice (Get-VMDvdDrive -VMName $Name)
Get-VMIntegrationService -VMName $Name | Enable-VMIntegrationService
if ((Get-VM -Name $Name).State -ne 'Running') {     Start-VM -Name $Name
}
Start-Process vmconnect.exe -ArgumentList 'localhost', $Name
Ok "VM $Name ligada. Na consola, instala o Ubuntu Server:"
Write-Host @"

  1. Idioma e teclado à tua escolha; tipo de instalação: «Ubuntu Server».
  2. Rede: deixa o DHCP (o IP aparece no ecrã).
  3. Armazenamento: «Use an entire disk» (predefinição).
  4. Perfil: nome do servidor «xdc-test», um utilizador e palavra-passe.
  5. SSH: marca «Install OpenSSH server». Não instales mais nada.
  6. Quando pedir para reiniciar, escolhe «Reboot Now» e carrega Enter se pedir para remover o ISO.

  Depois corre:  .\scripts\dev-vm.ps1 -Finish     (ejeta o ISO e mostra o IP)
"@
