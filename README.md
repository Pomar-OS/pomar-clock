🇧🇷 Português · [🇺🇸 English](README.en.md)

# Pomar Relógio

O Relógio do macOS: relógio mundial, alarmes que tocam com o app fechado, cronômetro e timer.

Faz parte do **[Pomar OS](https://github.com/Pomar-OS/pomar-os)**, que dá o jeito do Mac a qualquer computador com Ubuntu 24.04, principalmente aos Macs antigos. O desenvolvimento acontece no `pomar-os`; este repositório é uma cópia sincronizada a cada versão, para quem quer estudar ou reaproveitar só este programa.

![Relógio](https://raw.githubusercontent.com/Pomar-OS/pomar-os/main/docs/imagens/relogio-mundial.webp)

## O que faz

- Relógio Mundial com mostradores claros de dia e escuros à noite; busca cidades pelo nome em português
- A lista de cidades é a mesma do widget Relógio Mundial da Central de Notificações
- Alarmes com dias da semana, rótulo, som e Adiar (9 min); tocam mesmo com o app fechado
- Cronômetro com dígitos grandes ou mostrador analógico, voltas e a melhor e a pior volta em cores
- Timer com anel que esvazia, atalhos de 1 min a 1 h, a hora de término e som no fim
- Sons próprios, gerados no computador (Sinos, Cristal, Pulso, Brisa, Aurora)

## Atalhos

| Atalho | O que faz |
|---|---|
| ⌘1 / ⌘2 / ⌘3 / ⌘4 | Relógio Mundial / Alarmes / Cronômetro / Timer |
| ⌘N | novo alarme |
| Espaço | iniciar / parar o cronômetro |
| ⌘L | volta |
| ⌘R | zerar |
| ⇧⌘A | cronômetro analógico ou digital |

## Usar

O jeito mais simples é instalar o Pomar OS inteiro: veja o [guia de instalação](https://github.com/Pomar-OS/pomar-os/blob/main/docs/INSTALAR.md).

Para estudar ou rodar só este programa num Ubuntu 24.04 com KDE Plasma 5, o código está em `src/` (com `src/comum/`, a biblioteca comum dos apps). As dependências de cada app estão na etapa `75-macos.sh` do pomar-os.

Os nomes que aparecem na tela vêm do pacote de marca (`src/comum/marca.py`).

## Testes

Os arquivos `teste_*.py` rodam sem tela (`QT_QPA_PLATFORM=offscreen`), com dados e serviços falsos.

## Licença e autores

GPL-3.0. Criado por **Alan Grossi** e **Claude** (Anthropic), 2026.

