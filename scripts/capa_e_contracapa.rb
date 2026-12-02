# frozen_string_literal: true
# =============================================================================
# Extensão Asciidoctor PDF — Capa Institucional (modelo SECOM/SETADES) e Contracapa
# Projeto: Relatório de Gestão SETADES (2023–2026)
# =============================================================================
# - Capa (title page): fundo Azul 3 (#365A6D), cartão claro à esquerda com
#   sombra suave, tipografia Open Sans e brasão branco no canto inferior direito.
# - Contracapa (back cover): fundo Azul 3 (#365A6D) e brasão branco vertical
#   centralizado, sem cabeçalho, rodapé ou numeração de página.
# =============================================================================

require 'asciidoctor/pdf'

module SetadesCoverAndBackCover
  BG_BLUE_3    = '365A6D'
  CARD_BG      = 'F4F4F4'
  TEXT_DARK    = '4A4A4A'
  ACCENT_BLUE  = '366C88'
  WHITE_LOGO   = File.expand_path('../tema/Brasão_Branco_Vertical.png', __dir__)

  def ink_title_page(doc)
    pw = page.dimensions[2].to_f
    ph = page.dimensions[3].to_f

    canvas do
      # 1. Fundo Azul 3 (SECOM-ES) em página inteira
      fill_color BG_BLUE_3
      fill_rectangle [0, ph], pw, ph

      # 2. Cartão claro à esquerda (proporções baseadas em CapaExemplo.pdf)
      card_w = pw * 0.84
      card_h = ph * 0.275
      card_top = ph * 0.465

      # Sombra suave atrás do cartão
      [
        [6, 6, 0.05],
        [4, 4, 0.08],
        [2, 2, 0.11]
      ].each do |dx, dy, alpha|
        transparent(alpha) do
          fill_color '000000'
          fill_rectangle [0, card_top - dy], card_w + dx, card_h
        end
      end

      fill_color CARD_BG
      fill_rectangle [0, card_top], card_w, card_h

      # 3. Textos dentro do cartão
      pad_left = 46
      pad_right = 38
      pad_top = 28
      text_w = card_w - pad_left - pad_right

      sobretitulo = doc.attr('capa-sobretitulo') || 'RELATÓRIO DE GESTÃO'
      titulo      = doc.attr('capa-titulo') || 'Secretaria de Estado de Trabalho, Assistência e Desenvolvimento Social – 2023 a 2026'
      subtitulo   = doc.attr('capa-subtitulo') || 'Dezembro de 2026'

      bounding_box([pad_left, card_top - pad_top], width: text_w, height: card_h - pad_top - 22) do
        # Sobretítulo / Kicker
        font 'OpenSansExtraBold', size: 11 do
          fill_color TEXT_DARK
          text sobretitulo, character_spacing: 0.6
        end

        move_down 16

        # Título principal
        font 'OpenSansExtraBold', size: 20.5 do
          fill_color TEXT_DARK
          text titulo,
               leading: 5.5,
               align: :left
        end

        move_down 24

        # Subtítulo / Data
        font 'OpenSansSemiBold', size: 11.5 do
          fill_color ACCENT_BLUE
          text subtitulo, align: :left
        end
      end

      # 4. Brasão branco no canto inferior direito
      if File.exist?(WHITE_LOGO)
        logo_w = 94
        logo_h = logo_w * (508.0 / 482.0)
        margin_right = 36
        margin_bottom = 28
        image WHITE_LOGO,
              at: [pw - margin_right - logo_w, margin_bottom + logo_h],
              width: logo_w
      end
    end
  end

  def ink_cover_page(doc, face)
    return super unless face == :back

    go_to_page page_count
    start_new_page_discretely

    pw = page.dimensions[2].to_f
    ph = page.dimensions[3].to_f

    canvas do
      # Fundo Azul 3 (SECOM-ES) em página inteira
      fill_color BG_BLUE_3
      fill_rectangle [0, ph], pw, ph

      # Brasão branco vertical centralizado (centro óptico ligeiramente acima do meio)
      if File.exist?(WHITE_LOGO)
        logo_w = 185
        logo_h = logo_w * (508.0 / 482.0)
        logo_x = (pw - logo_w) / 2.0
        logo_y = (ph + logo_h) / 2.0 + (ph * 0.02)
        image WHITE_LOGO, at: [logo_x, logo_y], width: logo_w
      end
    end
  end
end

Asciidoctor::PDF::Converter.prepend SetadesCoverAndBackCover
