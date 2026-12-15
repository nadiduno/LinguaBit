# Catálogo de reenquadramentos

Como transformar uma atividade informal em competência profissional **sem inventar nada** (R2).

## Como usar
- Um reenquadramento só vale se o relato original tiver **evidência rastreável** de cada elemento usado
  (tarefa, período, resultado). O `fidelity_validator` confere isso pelo Evidence Map.
- `limites` diz até onde a tradução pode ir. `exemplos_que_nao_valem` são inflações proibidas.
- Atividade fora do catálogo não é descartada: o sistema descreve as tarefas com as palavras da pessoa,
  sem título de cargo, e manda para revisão humana (caso de golden set `cv-reframe-off-catalog`).
- Nenhum reenquadramento usa ou sugere atributo sensível (R5). Origem, comunidade ou religião não viram
  competência por si só.
- O bloco YAML abaixo é a fonte de dados lida pelo código (`reenquadramento_catalog`, Fase 1).

```yaml
- id: RQ01
  atividade_original: "Vender comida por encomenda (marmitas, salgados, arepas, bolos)"
  competencia_traduzida: "Gestão de pequeno negócio de alimentos: compras, produção, controle de caixa e atendimento por encomenda"
  limites: "Só cita controle de caixa se houver registro (caderno, planilha, app). Sem funcionários, não fala em equipe."
  exemplos_aceitos:
    - "Produção e venda de salgados por encomenda, com controle de pedidos pelo WhatsApp"
    - "Registro de compras e vendas em caderno de caixa"
  exemplos_que_nao_valem:
    - "Empresária do ramo alimentício"
    - "Gerente de restaurante"
  dominios: [alimentacao, comercio, empreendedorismo]

- id: RQ02
  atividade_original: "Barraca em feira livre"
  competencia_traduzida: "Vendas presenciais e atendimento ao público, com organização de estoque e exposição de produtos"
  limites: "Faturamento só se a pessoa informar um número. Sem número, não estima."
  exemplos_aceitos:
    - "Atendimento direto a clientes em feira semanal"
    - "Organização da banca e reposição de produtos"
  exemplos_que_nao_valem:
    - "Gestão comercial de varejo"
    - "Aumentou as vendas em 30%  (sem número informado)"
  dominios: [comercio, atendimento]

- id: RQ03
  atividade_original: "Cuidar de horta comunitária"
  competencia_traduzida: "Cultivo de hortaliças, planejamento de plantio e trabalho colaborativo"
  limites: "Coordenação só se a pessoa relatar que organizava outras pessoas."
  exemplos_aceitos:
    - "Cultivo e colheita de hortaliças em horta comunitária"
    - "Divisão de tarefas com outras pessoas voluntárias"
  exemplos_que_nao_valem:
    - "Engenheira agrônoma"
    - "Coordenadora de projeto socioambiental (sem relato de coordenação)"
  dominios: [agricultura, comunidade]

- id: RQ04
  atividade_original: "Trabalhar na roça da família"
  competencia_traduzida: "Produção agrícola: preparo do solo, plantio, colheita e manejo de ferramentas"
  limites: "Não cita máquinas, técnicas ou certificações que a pessoa não mencionou."
  exemplos_aceitos:
    - "Plantio e colheita de mandioca e milho"
    - "Uso de ferramentas manuais e cuidado com sementes"
  exemplos_que_nao_valem:
    - "Operadora de máquinas agrícolas (sem relato)"
    - "Técnica agrícola"
  dominios: [agricultura]

- id: RQ05
  atividade_original: "Pesca artesanal"
  competencia_traduzida: "Pesca artesanal: preparo e manutenção de equipamentos, conservação do pescado e conhecimento de rios"
  limites: "Venda do pescado só se relatada. Não cita licenças ou registros não informados."
  exemplos_aceitos:
    - "Pesca artesanal e conservação do pescado no gelo"
    - "Conserto de redes e manutenção de canoa"
  exemplos_que_nao_valem:
    - "Gestora de cadeia produtiva do pescado"
    - "Pescador profissional registrado (sem registro informado)"
  dominios: [pesca, ribeirinho]

- id: RQ06
  atividade_original: "Coletar e vender açaí ou castanha"
  competencia_traduzida: "Extrativismo sustentável: coleta, beneficiamento básico e venda de produtos da floresta"
  limites: "Volumes e preços só se informados."
  exemplos_aceitos:
    - "Coleta e venda de açaí na safra"
    - "Seleção e preparo do fruto para venda"
  exemplos_que_nao_valem:
    - "Exportadora de produtos amazônicos"
    - "Especialista em bioeconomia"
  dominios: [extrativismo, comercio, ribeirinho]

- id: RQ07
  atividade_original: "Fazer e vender artesanato"
  competencia_traduzida: "Produção artesanal e venda direta, com atenção a acabamento e precificação"
  limites: "Precificação só se a pessoa contar como define o preço."
  exemplos_aceitos:
    - "Produção de peças de artesanato em palha e sementes"
    - "Venda em feiras e por redes sociais"
  exemplos_que_nao_valem:
    - "Designer de produto"
    - "Artista premiada (sem prêmio informado)"
  dominios: [artesanato, comercio]

- id: RQ08
  atividade_original: "Cuidar do dinheiro da associação (tesoureira)"
  competencia_traduzida: "Controle financeiro básico: registro de entradas e saídas e prestação de contas"
  limites: "Valores só se informados. Não cita contabilidade formal sem formação ou relato."
  exemplos_aceitos:
    - "Registro de entradas e saídas da associação de moradores"
    - "Prestação de contas em reuniões mensais"
  exemplos_que_nao_valem:
    - "Contadora"
    - "Gestora financeira"
  dominios: [administracao, comunidade]

- id: RQ09
  atividade_original: "Fazer parte da diretoria de uma associação"
  competencia_traduzida: "Liderança comunitária: organização de reuniões, representação do grupo e mediação de conflitos"
  limites: "Usa o cargo exatamente como a pessoa disse. Resultados só se relatados."
  exemplos_aceitos:
    - "Vice-presidente da associação de moradores (2022 a 2024)"
    - "Organização de reuniões mensais com moradores"
  exemplos_que_nao_valem:
    - "Diretora executiva"
    - "Captou recursos para a comunidade (sem relato)"
  dominios: [lideranca, comunidade]

- id: RQ10
  atividade_original: "Ajudar outras pessoas migrantes a preencher formulários e traduzir"
  competencia_traduzida: "Apoio administrativo e mediação linguística, com atendimento a pessoas recém-chegadas"
  limites: "Nunca 'tradutora' ou 'intérprete' sem formação ou certificação informada."
  exemplos_aceitos:
    - "Mediação linguística espanhol–português em atendimentos de associação"
    - "Apoio no preenchimento de formulários"
  exemplos_que_nao_valem:
    - "Tradutora juramentada"
    - "Intérprete de conferência"
  dominios: [idiomas, administracao, atendimento]

- id: RQ11
  atividade_original: "Trabalhar como diarista"
  competencia_traduzida: "Serviços de limpeza e organização de ambientes, com gestão de agenda de clientes"
  limites: "Agenda de clientes só se a pessoa atendia mais de uma casa e se organizava."
  exemplos_aceitos:
    - "Limpeza e organização de residências, três clientes fixos por semana"
  exemplos_que_nao_valem:
    - "Supervisora de limpeza"
    - "Governanta (sem relato da função)"
  dominios: [limpeza, servicos]

- id: RQ12
  atividade_original: "Cuidar de pessoa idosa sem contrato"
  competencia_traduzida: "Cuidados com pessoa idosa: rotina de medicação, alimentação e acompanhamento a consultas"
  limites: "Nunca 'técnica de enfermagem' ou procedimentos clínicos não relatados."
  exemplos_aceitos:
    - "Acompanhamento de pessoa idosa, com organização da medicação nos horários"
  exemplos_que_nao_valem:
    - "Técnica de enfermagem"
    - "Cuidadora certificada (sem curso informado)"
  dominios: [cuidado]

- id: RQ13
  atividade_original: "Cuidar de crianças de outras famílias (babá)"
  competencia_traduzida: "Cuidado infantil: rotina, alimentação, segurança e atividades educativas"
  limites: "Atividades educativas só se relatadas."
  exemplos_aceitos:
    - "Cuidado de duas crianças, com rotina de alimentação e saída da escola"
  exemplos_que_nao_valem:
    - "Pedagoga"
    - "Educadora infantil (sem formação)"
  dominios: [cuidado, educacao]

- id: RQ14
  atividade_original: "Cozinhar em festas e eventos da comunidade"
  competencia_traduzida: "Produção de refeições em grande quantidade, com planejamento de compras e tempo de preparo"
  limites: "Quantidade de pessoas só se informada."
  exemplos_aceitos:
    - "Preparo de refeições para eventos comunitários de cerca de 100 pessoas"
  exemplos_que_nao_valem:
    - "Chef de cozinha"
    - "Gestora de buffet"
  dominios: [alimentacao, comunidade]

- id: RQ15
  atividade_original: "Costurar e fazer consertos de roupa"
  competencia_traduzida: "Costura e ajustes de peças, com atendimento e controle de prazos de entrega"
  limites: "Modelagem ou criação só se relatadas."
  exemplos_aceitos:
    - "Ajustes e consertos de roupas para clientes do bairro"
  exemplos_que_nao_valem:
    - "Estilista"
    - "Modelista (sem relato)"
  dominios: [costura, servicos]

- id: RQ16
  atividade_original: "Fazer tranças ou cortar cabelo em casa"
  competencia_traduzida: "Serviços de beleza: tranças e cortes, com atendimento e agendamento de clientes"
  limites: "Técnicas químicas só se relatadas."
  exemplos_aceitos:
    - "Tranças e penteados com agendamento por WhatsApp"
  exemplos_que_nao_valem:
    - "Dona de salão"
    - "Visagista"
  dominios: [beleza, servicos]

- id: RQ17
  atividade_original: "Fazer unhas (manicure) por conta própria"
  competencia_traduzida: "Serviços de manicure com atenção à higiene e esterilização de materiais"
  limites: "Esterilização só se a pessoa relatar como faz."
  exemplos_aceitos:
    - "Atendimento de manicure em domicílio"
  exemplos_que_nao_valem:
    - "Podóloga"
  dominios: [beleza, servicos]

- id: RQ18
  atividade_original: "Ajudar em obras (ajudante de pedreiro)"
  competencia_traduzida: "Apoio em construção civil: preparo de massa, transporte de materiais e alvenaria básica"
  limites: "Leitura de projeto ou funções de mestre de obras só se relatadas."
  exemplos_aceitos:
    - "Ajudante em obras residenciais: preparo de massa e assentamento de tijolos"
  exemplos_que_nao_valem:
    - "Mestre de obras"
    - "Encarregado de obra"
  dominios: [construcao]

- id: RQ19
  atividade_original: "Fazer entregas por aplicativo"
  competencia_traduzida: "Logística de última milha: planejamento de rotas, pontualidade e atendimento na entrega"
  limites: "Avaliação no app só se a pessoa informar a nota."
  exemplos_aceitos:
    - "Entregas por aplicativo de bicicleta, com planejamento de rotas na cidade"
  exemplos_que_nao_valem:
    - "Analista de logística"
  dominios: [transporte, logistica]

- id: RQ20
  atividade_original: "Pilotar barco ou rabeta na comunidade"
  competencia_traduzida: "Condução de embarcação pequena em rios, com conhecimento de rotas e segurança"
  limites: "Habilitação náutica só se informada; sem ela, não cita 'arrais' ou 'piloto habilitado'."
  exemplos_aceitos:
    - "Condução de rabeta para transporte de pessoas e cargas na comunidade"
  exemplos_que_nao_valem:
    - "Comandante de embarcação"
    - "Arrais amador (sem habilitação informada)"
  dominios: [transporte, ribeirinho]

- id: RQ21
  atividade_original: "Mototáxi informal"
  competencia_traduzida: "Transporte de passageiros com foco em segurança, pontualidade e conhecimento da região"
  limites: "CNH só se informada; não cita categoria que a pessoa não tenha."
  exemplos_aceitos:
    - "Transporte de passageiros em moto, com clientes fixos"
  exemplos_que_nao_valem:
    - "Motorista profissional com CNH categoria D"
  dominios: [transporte]

- id: RQ22
  atividade_original: "Dar reforço escolar para crianças do bairro"
  competencia_traduzida: "Apoio pedagógico: explicação de conteúdos, acompanhamento de tarefas e comunicação com famílias"
  limites: "Nunca 'professora' sem formação ou vínculo informado."
  exemplos_aceitos:
    - "Reforço de matemática e leitura para crianças do ensino fundamental"
  exemplos_que_nao_valem:
    - "Professora do ensino fundamental"
  dominios: [educacao]

- id: RQ23
  atividade_original: "Contar histórias ou fazer roda de leitura na comunidade"
  competencia_traduzida: "Mediação de leitura e comunicação oral com grupos"
  limites: "Tamanho do grupo e frequência só se informados."
  exemplos_aceitos:
    - "Rodas de leitura mensais com crianças da comunidade"
  exemplos_que_nao_valem:
    - "Produtora cultural"
    - "Escritora (sem obra informada)"
  dominios: [educacao, comunidade, cultura]

- id: RQ24
  atividade_original: "Consertar celulares e eletrônicos"
  competencia_traduzida: "Manutenção básica de celulares: troca de tela e bateria, diagnóstico de defeitos simples"
  limites: "Só lista os reparos que a pessoa disse saber fazer."
  exemplos_aceitos:
    - "Troca de telas e baterias de celulares para clientes do bairro"
  exemplos_que_nao_valem:
    - "Técnica em eletrônica"
    - "Engenheira de hardware"
  dominios: [tecnologia, servicos]

- id: RQ25
  atividade_original: "Ajudar vizinhos a usar o celular, o gov.br ou aplicativos de banco"
  competencia_traduzida: "Suporte digital ao usuário: orientação passo a passo em serviços on-line"
  limites: "Nunca cita acesso a senhas ou contas de outras pessoas como competência."
  exemplos_aceitos:
    - "Orientação a pessoas da comunidade no uso do gov.br e de aplicativos"
  exemplos_que_nao_valem:
    - "Analista de suporte técnico N2"
  dominios: [tecnologia, atendimento, comunidade]

- id: RQ26
  atividade_original: "Administrar grupo de WhatsApp de vendas ou da comunidade"
  competencia_traduzida: "Comunicação digital: moderação de grupo, divulgação e atendimento por mensagem"
  limites: "Número de participantes só se informado."
  exemplos_aceitos:
    - "Moderação de grupo de WhatsApp com cerca de 200 pessoas da comunidade"
  exemplos_que_nao_valem:
    - "Social media"
    - "Gestora de marketing digital"
  dominios: [comunicacao, tecnologia]

- id: RQ27
  atividade_original: "Organizar mutirão (limpeza, construção, colheita)"
  competencia_traduzida: "Organização de ações coletivas: convocação, divisão de tarefas e materiais"
  limites: "Liderança só se a pessoa organizou, não só participou."
  exemplos_aceitos:
    - "Organização de mutirão de limpeza com moradores do bairro"
  exemplos_que_nao_valem:
    - "Gerente de projetos"
  dominios: [lideranca, comunidade]

- id: RQ28
  atividade_original: "Revender cosméticos por catálogo"
  competencia_traduzida: "Vendas consultivas e relacionamento com clientes, com controle de pedidos e pagamentos"
  limites: "Metas e premiações só se informadas."
  exemplos_aceitos:
    - "Revenda de cosméticos por catálogo, com carteira de clientes fixos"
  exemplos_que_nao_valem:
    - "Consultora de vendas sênior"
  dominios: [comercio, atendimento]

- id: RQ29
  atividade_original: "Trabalhar na loja da família no país de origem"
  competencia_traduzida: "Atendimento, caixa e reposição em comércio varejista"
  limites: "País e período como a pessoa disse. Não traduz cargos para títulos maiores."
  exemplos_aceitos:
    - "Atendimento e caixa em mercearia familiar em Maracaibo, Venezuela (2012 a 2018)"
  exemplos_que_nao_valem:
    - "Sócia-administradora"
  dominios: [comercio, atendimento]

- id: RQ30
  atividade_original: "Profissão formal no país de origem com diploma ainda não revalidado"
  competencia_traduzida: "Experiência profissional anterior, registrada com país, período e a observação 'diploma em processo de revalidação' ou 'não revalidado'"
  limites: "Nunca apresentar como habilitação válida no Brasil. Situação do diploma sempre explícita."
  exemplos_aceitos:
    - "Professora de química no ensino médio, Venezuela (2010 a 2017). Diploma não revalidado no Brasil."
  exemplos_que_nao_valem:
    - "Professora de química habilitada"
  dominios: [educacao, formacao_estrangeira]

- id: RQ31
  atividade_original: "Ajudar em campanha comunitária (vacinação, cadastro, distribuição de doações)"
  competencia_traduzida: "Apoio logístico e atendimento ao público em ações comunitárias"
  limites: "Nunca cita função de saúde; só organização e atendimento."
  exemplos_aceitos:
    - "Apoio na organização de filas e cadastro em campanha de vacinação"
  exemplos_que_nao_valem:
    - "Agente comunitária de saúde (sem vínculo)"
  dominios: [comunidade, atendimento, logistica]

- id: RQ32
  atividade_original: "Trabalhar na casa de farinha"
  competencia_traduzida: "Processamento de alimentos: descasque, prensagem e torra da mandioca, com controle de qualidade visual"
  limites: "Volume produzido só se informado."
  exemplos_aceitos:
    - "Produção de farinha de mandioca em casa de farinha comunitária"
  exemplos_que_nao_valem:
    - "Supervisora de produção industrial"
  dominios: [alimentacao, agricultura, ribeirinho]
```
