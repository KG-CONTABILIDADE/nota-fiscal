# KG NFS-e Desktop (Windows)
Emite NFS-e pela API oficial (Sefin Nacional) com o certificado A1 do prestador. Gratuito: sem intermediário.
Usa a biblioteca MIT `PyNFSeNacionalGT` (DPS, XMLDSig e mTLS).

## Gerar o .exe (uma vez, no Windows com Python 3.10+)
1. Extraia a pasta e dê dois cliques em `build.bat`.
2. Abra `dist\KG-NFSe.exe`. O navegador abre em http://127.0.0.1:8765 (só acessível neste computador).

## Primeiro uso
1. Configuração: dados do prestador, caminho do .pfx e ambiente **Homologação**.
2. Cadastre clientes, emita em homologação e confira XML/PDF.
3. Só depois mude para Produção.

Dados: %APPDATA%\KG-NFSe\dados.json (faça cópia). Notas XML/PDF: %APPDATA%\KG-NFSe\notas.
A senha do certificado fica só na memória. Nunca coloque o .pfx em GitHub/Netlify.

## Personalizar a marca
Abra `web/index.html` num editor de texto (Bloco de Notas). Nas primeiras linhas de `<style>` troque as 3 cores (roxo, lilás, bege) e nas primeiras linhas de `<script>` o nome, subtítulo, sigla e endereço do logotipo. Gere o `.exe` de novo depois de alterar.

## Provedores
- Gratuito: API oficial (Sefin Nacional) com o certificado A1 — emite, cancela e busca notas no Ambiente Nacional.
- Pago: Focus NFe (token em Configuração > Avançado) — emite, cancela e atualiza o status.
Em Simples Nacional (ME/EPP) o campo "% total de tributos do Simples" é obrigatório.

## Gerar o .exe pelo GitHub (sem instalar Python)
1. Crie um repositório PRIVADO no GitHub e envie o CONTEÚDO desta pasta (a pasta `.github` deve ficar na raiz do repositório). Nunca envie o `.pfx`.
2. Aba **Actions** > "Gerar KG-NFSe.exe" > **Run workflow**. Em ~5 minutos baixe o `KG-NFSe.exe` em *Artifacts*.
3. Para publicar em Releases, crie uma tag (ex.: `v1.0`).

## Lote e relatórios
- Lote: importe Excel/CSV (use "Baixar modelo"), ou "Repetir mês anterior"; confira as linhas e emita. A leitura de .xlsx precisa de internet; sem ela, salve como CSV.
- Relatórios: faturamento e ISS estimado por mês/cliente, com exportação CSV. O ISS usa a alíquota de Configuração > Avançado.
