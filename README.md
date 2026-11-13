# Fluxo VBA Teste

Código de `Documents\Fluxo VBA Teste` (painel central, validador/distribuidor, cópias dos fluxos, RPAs, scripts de envio, painel M2, Kanban).

Este repositório recebe **só código**: planilhas, CSV, logs, HTML gerado, perfis do navegador e dependências ficam fora.

## Atualizar
```
cd "Documents\Fluxo VBA Teste\Repositorios"
python sincronizar_fluxo_vba_teste.py --listar   # confere o que entraria
python sincronizar_fluxo_vba_teste.py
cd Fluxo-VBA-Teste
git add -A && git commit -m "Atualiza" && git push
```

## Segredos
A senha SMTP dos `enviar.py` fica em `config_local.py` ao lado de cada um (ignorado pelo git). As senhas do RPA ficam no Cofre de Credenciais do Windows (`credenciais.py`).
