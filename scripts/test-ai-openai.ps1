[CmdletBinding()]
param(
    [ValidateSet('Check', 'Fixture', 'Live')]
    [string]$Mode = 'Fixture',
    [switch]$NonInteractive
)

# Dedicated synthetic PostgreSQL and Python 3.14; never loads BE/.env or AWS keys.
$ErrorActionPreference = 'Stop'
$taskRepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$taskImage = 'gapzero-ai-openai-local:latest'
$taskOriginalKey = $env:GAPZERO_AI_API_KEY
$taskKeyPointer = [IntPtr]::Zero
$taskSecureKey = $null
Push-Location -LiteralPath $taskRepoRoot
try {
    if ($Mode -eq 'Live') {
        if ([string]::IsNullOrWhiteSpace($env:GAPZERO_AI_API_KEY)) {
            $env:GAPZERO_AI_API_KEY = [Environment]::GetEnvironmentVariable('GAPZERO_AI_API_KEY', 'User')
        }
        if ([string]::IsNullOrWhiteSpace($env:GAPZERO_AI_API_KEY)) {
            if ($NonInteractive) {
                throw 'GAPZERO_AI_API_KEY is missing. No OpenAI calls were made.'
            }
            $taskSecureKey = Read-Host 'OpenAI project API key (hidden input)' -AsSecureString
            $taskKeyPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($taskSecureKey)
            $env:GAPZERO_AI_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($taskKeyPointer)
        }
        if ([string]::IsNullOrWhiteSpace($env:GAPZERO_AI_API_KEY)) {
            throw 'An API key is required. No OpenAI calls were made.'
        }
        Write-Host 'LIVE: synthetic metadata only; at most two paid calls, with no automatic retry.'
    }

    & docker info --format '{{.ServerVersion}}'
    if ($LASTEXITCODE -ne 0) { throw 'Start Docker Desktop with Linux containers first.' }

    & docker build --quiet --file BE/tests/Dockerfile --tag $taskImage .
    if ($LASTEXITCODE -ne 0) { throw 'The isolated Python environment could not be built.' }

    & docker compose -f docker-compose.ai-local.yml up -d --wait
    if ($LASTEXITCODE -ne 0) { throw 'The dedicated synthetic PostgreSQL is not ready.' }
    $taskDbId = & docker compose -f docker-compose.ai-local.yml ps -q db
    if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($taskDbId)) { throw 'Synthetic database container not found.' }

    $taskDockerArgs = @(
        'run', '--rm', '--network', "container:$($taskDbId.Trim())",
        '--env', 'GAPZERO_AI_LOCAL_ADMIN_DSN=postgresql://ai_local:synthetic-only@127.0.0.1:5432/postgres'
    )
    if ($Mode -eq 'Live') {
        # Pass the variable name, never its value as a command-line argument.
        $taskDockerArgs += @('--env', 'GAPZERO_AI_API_KEY')
    }
    foreach ($taskSetting in @(
        'MODEL', 'DAILY_BUDGET_USD', 'USER_DAILY_LIMIT', 'GLOBAL_DAILY_LIMIT', 'DAILY_TOKEN_LIMIT',
        'INPUT_USD_PER_MILLION', 'CACHE_WRITE_USD_PER_MILLION', 'OUTPUT_USD_PER_MILLION',
        'MAX_INPUT_BYTES', 'MAX_OUTPUT_TOKENS', 'TIMEOUT_SECONDS'
    )) {
        $taskSettingName = "GAPZERO_AI_$taskSetting"
        if (-not [string]::IsNullOrWhiteSpace([Environment]::GetEnvironmentVariable($taskSettingName, 'Process'))) {
            $taskDockerArgs += @('--env', $taskSettingName)
        }
    }
    $taskDockerArgs += @($taskImage, 'python', 'BE/ai_assist_local.py')
    if ($Mode -eq 'Check') { $taskDockerArgs += '--check' }
    else { $taskDockerArgs += '--smoke' }
    if ($Mode -eq 'Live') { $taskDockerArgs += '--live' }

    & docker @taskDockerArgs
    if ($LASTEXITCODE -ne 0) { throw 'AI verification failed. No automatic retry was attempted.' }
    Write-Host 'Verification completed. Reservations remain in the synthetic PostgreSQL volume.'
} finally {
    if ($taskKeyPointer -ne [IntPtr]::Zero) {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($taskKeyPointer)
    }
    if ($null -ne $taskSecureKey) { $taskSecureKey.Dispose() }
    if ($null -eq $taskOriginalKey) { Remove-Item Env:\GAPZERO_AI_API_KEY -ErrorAction SilentlyContinue }
    else { $env:GAPZERO_AI_API_KEY = $taskOriginalKey }
    Pop-Location
}
