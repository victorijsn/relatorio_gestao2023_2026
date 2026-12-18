# frozen_string_literal: true

require 'cgi'
require 'fileutils'
require 'pathname'
require 'asciidoctor'

ROOT = Pathname.new(__dir__).parent
OUTPUT = ROOT.join('dist/site')
INDEX = ROOT.join('index.adoc')

Page = Struct.new(:source, :route, :title, keyword_init: true)

def relative_path(from, to)
  Pathname.new(to).relative_path_from(Pathname.new(File.dirname(from))).to_s
end

def link(from, to, label)
  %(<a href="#{CGI.escapeHTML(relative_path(from, to))}">#{CGI.escapeHTML(label)}</a>)
end

def unit_links(from, units)
  items = units.map { |unit| "<li>#{link(from, unit.route, unit.title)}</li>" }.join
  %(<ul class="unit-links">#{items}</ul>)
end

def write_page(route, html, group: nil)
  crumbs = [link(route, 'index.html', 'Início')]
  crumbs << link(route, group.route, group.title) if group
  crumbs << link(route, 'relatorio.html', 'Relatório completo') unless route == 'relatorio.html'
  home = relative_path(route, 'index.html')
  logo = relative_path(route, 'assets/brasao-setades.png')
  header = <<~HTML
    <header class="site-header">
      <div class="site-brand">
        <a href="#{home}"><img src="#{logo}" width="264" height="100" alt="SETADES — Governo do Estado do Espírito Santo"></a>
      </div>
      <nav class="site-nav" aria-label="Navegação do relatório">#{crumbs.join}</nav>
    </header>
  HTML
  style = relative_path(route, 'site.css')
  html = html.sub('</head>', %(<link rel="stylesheet" href="#{style}">\n</head>))
             .sub(/<body\b[^>]*>/) { |body| "#{body}\n#{header}" }
  destination = OUTPUT.join(route)
  FileUtils.mkdir_p(destination.dirname)
  destination.write(html, encoding: 'UTF-8')
end

master = INDEX.read(encoding: 'UTF-8')
groups = {}
master.scan(%r{^include::capitulos/([A-Z]+)/([^\[\r\n]+)\.adoc\[}) do |area, name|
  source = ROOT.join('capitulos', area, "#{name}.adoc")
  route = if name == '_index'
            "#{area.downcase}/index.html"
          else
            "#{area.downcase}/#{name.delete_prefix("#{area}-").downcase}/index.html"
          end
  title = Asciidoctor.load_file(source.to_s, safe: :safe, parse_header_only: true).doctitle
  abort "Capítulo sem título: #{source}" if title.nil? || title.empty?

  page = Page.new(source: source, route: route, title: title)
  if name == '_index'
    groups[area] = [page, []]
  else
    groups.fetch(area).last << page
  end
end
abort 'Nenhuma unidade encontrada em index.adoc' if groups.empty?

attributes = {
  'lang' => 'pt-BR',
  'toc-title' => 'Nesta página',
  'figure-caption' => 'Figura',
  'table-caption' => 'Tabela',
  'imagesdir' => ROOT.to_s,
  'webfonts' => nil,
  'data-uri' => ''
}
options = { safe: :safe, header_footer: true, attributes: attributes }
logger = Asciidoctor::MemoryLogger.new
Asciidoctor::LoggerManager.logger = logger

directory = groups.values.map do |group, units|
  <<~HTML
    <section class="unit-group">
      <h2>#{link('index.html', group.route, group.title)}</h2>
      #{unit_links('index.html', units)}
    </section>
  HTML
end.join
home = <<~ADOC
  = Relatório de Gestão SETADES • 2023–2026

  ++++
  <div class="unit-directory">#{directory}</div>
  ++++
ADOC
write_page('index.html', Asciidoctor.convert(home, **options))
complete = Asciidoctor.convert_file(INDEX.to_s, **options, to_file: false,
                                    attributes: attributes.merge('toc-title' => 'Sumário'))
write_page('relatorio.html', complete)

pages = {}
parent_groups = {}
groups.each_value do |group, units|
  overview = Asciidoctor.convert_file(group.source.to_s, **options, to_file: false)
  menu = %(<nav class="group-units" aria-label="Unidades desta área"><h2>Unidades</h2>#{unit_links(group.route, units)}</nav>)
  overview = overview.sub(/<div id="content">/) { |content| "#{content}\n#{menu}" }
  pages[group.route] = overview

  units.each do |unit|
    pages[unit.route] = Asciidoctor.convert_file(
      unit.source.to_s, **options, to_file: false, doctype: 'book',
      attributes: attributes.merge('toc' => 'auto', 'toclevels' => '1')
    )
    parent_groups[unit.route] = group
  end
end

anchor_pages = Hash.new { |anchors, id| anchors[id] = [] }
pages.each do |route, html|
  html.scan(/\sid="([^"]+)"/).flatten.uniq.each { |id| anchor_pages[id] << route }
end
complete_anchors = complete.scan(/\sid="([^"]+)"/).flatten

# As referências locais do relatório consolidado podem apontar para outra unidade no site.
pages.each do |route, html|
  html = html.gsub(/(<a\b[^>]*\shref=")#([^"]+)"/) do |original|
    prefix, id = Regexp.last_match.captures
    destinations = anchor_pages[id]
    next original if destinations.include?(route)

    target = destinations.first if destinations.one?
    target ||= 'relatorio.html' if complete_anchors.include?(id)
    target ? %(#{prefix}#{relative_path(route, target)}##{id}") : original
  end
  write_page(route, html, group: parent_groups[route])
end

FileUtils.cp(ROOT.join('tema/site.css'), OUTPUT)
assets = OUTPUT.join('assets')
FileUtils.mkdir_p(assets)
FileUtils.cp(ROOT.join('tema/Brasão Setades.png'), assets.join('brasao-setades.png'))
%w[open-sans-latin-normal.woff2 open-sans-latin-italic.woff2 OFL.txt].each do |file|
  FileUtils.cp(ROOT.join('tema/fonts/web', file), assets)
end
logger.messages.each { |entry| warn "#{entry[:severity]}: #{entry[:message]}" }
exit 1 if logger.max_severity && logger.max_severity >= Logger::ERROR
