# Inicializa el repositorio Git de SAAPRE con la identidad indicada.
# Ejecutar desde la raíz del proyecto:  powershell -ExecutionPolicy Bypass -File scripts\init-repo.ps1
$ErrorActionPreference = "Stop"

# Los archivos de CI y de pre-commit se entregan como plantillas; se copian a su ubicación real.
New-Item -ItemType Directory -Force .github\workflows | Out-Null
Copy-Item infra\ci-templates\ci.yml .github\workflows\ci.yml -Force
Copy-Item infra\ci-templates\dependabot.yml .github\dependabot.yml -Force
Copy-Item infra\ci-templates\pre-commit-config.yaml .pre-commit-config.yaml -Force

git init -b main
git config user.name "Jhosep Mollapaza"
git config user.email "jmollapazam@ulasalle.edu.pe"

# Seguridad: confirmar que ningún archivo con secretos entra al repositorio.
$riesgo = git ls-files --others --exclude-standard | Select-String -Pattern '(^|/)\.env$|\.pem$|\.key$'
if ($riesgo) { Write-Error "Hay archivos sensibles sin ignorar: $riesgo"; exit 1 }

git add .
git commit -m "chore: estructura inicial del repositorio SAAPRE"

Write-Host ""
Write-Host "Repositorio local listo. Para publicarlo en GitHub (privado):"
Write-Host "  gh repo create SAAPRE --private --source=. --remote=origin --push"
Write-Host "o crea el repositorio vacío en github.com y ejecuta:"
Write-Host "  git remote add origin https://github.com/<usuario>/SAAPRE.git"
Write-Host "  git push -u origin main"
