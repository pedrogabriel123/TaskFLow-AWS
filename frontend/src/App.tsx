import { useCallback, useEffect, useState } from 'react'
import './App.css'

type Operacao = 'word_count' | 'frequent_words' | 'uppercase' | 'text_stats'
type Estado = 'pending' | 'processing' | 'completed' | 'failed'

interface Tarefa {
  id: string
  input_text: string
  operation: Operacao
  status: Estado
  result: string | null
  created_at: string
  updated_at: string
}

const operacoes: { valor: Operacao; nome: string; descricao: string }[] = [
  { valor: 'word_count', nome: 'Contagem de palavras', descricao: 'Conta as palavras do texto.' },
  { valor: 'frequent_words', nome: 'Palavras frequentes', descricao: 'Identifica as palavras mais frequentes.' },
  { valor: 'uppercase', nome: 'Converter para maiúsculas', descricao: 'Transforma todo o texto em letras maiúsculas.' },
  { valor: 'text_stats', nome: 'Estatísticas do texto', descricao: 'Analisa as características do texto.' },
]

const nomesEstados: Record<Estado, string> = {
  pending: 'Pendente',
  processing: 'Processando',
  completed: 'Concluída',
  failed: 'Falhou',
}

function App() {
  const [tarefas, definirTarefas] = useState<Tarefa[]>([])
  const [texto, definirTexto] = useState('')
  const [operacao, definirOperacao] = useState<Operacao>('word_count')
  const [carregando, definirCarregando] = useState(false)
  const [erro, definirErro] = useState('')
  const [selecionada, definirSelecionada] = useState<string | null>(null)
  const [apiOnline, definirApiOnline] = useState(false)

  const carregarTarefas = useCallback(async () => {
    try {
      const resposta = await fetch('/api/tasks')
      if (!resposta.ok) throw new Error('Não foi possível carregar as tarefas.')

      const dados: Tarefa[] = await resposta.json()
      definirTarefas(dados)
      definirApiOnline(true)
    } catch {
      definirApiOnline(false)
      definirErro('Não foi possível conectar à API. Verifique a conexão com o servidor.')
    }
  }, [])

  useEffect(() => {
    carregarTarefas()

    const intervalo = window.setInterval(carregarTarefas, 3000)
    return () => window.clearInterval(intervalo)
  }, [carregarTarefas])

  async function criarTarefa(evento: React.FormEvent<HTMLFormElement>) {
    evento.preventDefault()
    definirErro('')

    if (!texto.trim()) {
      definirErro('Digite um texto para processar.')
      return
    }

    definirCarregando(true)

    try {
      const resposta = await fetch('/api/tasks', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          input_text: texto,
          operation: operacao,
        }),
      })

      if (!resposta.ok) {
        const dados = await resposta.json()
        throw new Error(dados.detail || 'Erro ao criar tarefa.')
      }

      const tarefa: Tarefa = await resposta.json()
      definirTexto('')
      definirSelecionada(tarefa.id)
      await carregarTarefas()
    } catch (erroCapturado) {
      definirErro(erroCapturado instanceof Error ? erroCapturado.message : 'Erro inesperado.')
    } finally {
      definirCarregando(false)
    }
  }

  const total = tarefas.length
  const concluidas = tarefas.filter(t => t.status === 'completed').length
  const pendentes = tarefas.filter(t => t.status === 'pending' || t.status === 'processing').length
  const falhas = tarefas.filter(t => t.status === 'failed').length

  const tarefaSelecionada = tarefas.find(t => t.id === selecionada)

  function formatarData(data: string) {
    return new Date(data).toLocaleString('pt-BR')
  }

  return (
    <main className="aplicacao">
      <aside className="barra-lateral">
        <div className="marca">
          <div className="marca-icone">T</div>
          <div>
            <strong>TaskFlow</strong>
            <span>Distributed Processing</span>
          </div>
        </div>

        <nav>
          <a className="navegacao-ativa" href="#painel">▦ <span>Painel</span></a>
          <a href="#nova-tarefa">＋ <span>Nova tarefa</span></a>
          <a href="#tarefas">☷ <span>Todas as tarefas</span></a>
        </nav>

        <div className="lateral-inferior">
          <div className="status-servidor">
            <span className={`indicador ${apiOnline ? 'online' : 'offline'}`} />
            <div>
              <strong>Servidor API</strong>
              <small>{apiOnline ? 'Conectado' : 'Desconectado'}</small>
            </div>
          </div>
          <span className="versao">TaskFlow AWS · v1.0</span>
        </div>
      </aside>

      <section className="conteudo">
        <header className="cabecalho">
          <div>
            <span className="sobretitulo">GERENCIAMENTO</span>
            <h1>Painel de tarefas</h1>
            <p>Acompanhe e gerencie o processamento distribuído.</p>
          </div>
          <div className="usuario">
            <div className="avatar">TF</div>
            <span>TaskFlow Admin</span>
          </div>
        </header>

        <section id="painel" className="indicadores">
          <article className="cartao-indicador">
            <span>Total de tarefas</span>
            <strong>{total}</strong>
            <small>Tarefas registradas</small>
          </article>
          <article className="cartao-indicador">
            <span>Concluídas</span>
            <strong className="texto-verde">{concluidas}</strong>
            <small>Processamento finalizado</small>
          </article>
          <article className="cartao-indicador">
            <span>Em andamento</span>
            <strong className="texto-azul">{pendentes}</strong>
            <small>Pendentes ou processando</small>
          </article>
          <article className="cartao-indicador">
            <span>Falhas</span>
            <strong className="texto-vermelho">{falhas}</strong>
            <small>Tarefas com erro</small>
          </article>
        </section>

        {erro && (
          <div className="mensagem-erro">
            <span>{erro}</span>
            <button onClick={() => definirErro('')}>×</button>
          </div>
        )}

        <section id="nova-tarefa" className="painel-formulario">
          <div className="titulo-secao">
            <div>
              <span className="sobretitulo">PROCESSAMENTO</span>
              <h2>Criar nova tarefa</h2>
              <p>Informe o conteúdo e selecione a operação desejada.</p>
            </div>
            <span className="icone-secao">＋</span>
          </div>

          <form onSubmit={criarTarefa}>
            <label htmlFor="texto">Texto para processamento</label>
            <textarea
              id="texto"
              value={texto}
              onChange={evento => definirTexto(evento.target.value)}
              placeholder="Digite ou cole aqui o texto que será processado..."
              maxLength={10000}
              required
            />
            <div className="contador">{texto.length.toLocaleString('pt-BR')} / 10.000 caracteres</div>

            <label htmlFor="operacao">Operação</label>
            <select
              id="operacao"
              value={operacao}
              onChange={evento => definirOperacao(evento.target.value as Operacao)}
            >
              {operacoes.map(item => (
                <option key={item.valor} value={item.valor}>{item.nome}</option>
              ))}
            </select>

            <div className="descricao-operacao">
              {operacoes.find(item => item.valor === operacao)?.descricao}
            </div>

            <button className="botao-principal" type="submit" disabled={carregando || !texto.trim()}>
              {carregando ? 'Enviando...' : '＋  Enviar tarefa para processamento'}
            </button>
          </form>
        </section>

        <section id="tarefas" className="painel-tarefas">
          <div className="titulo-secao">
            <div>
              <span className="sobretitulo">MONITORAMENTO</span>
              <h2>Tarefas recentes</h2>
              <p>Atualização automática a cada 3 segundos.</p>
            </div>
            <button className="botao-atualizar" onClick={carregarTarefas}>↻ Atualizar</button>
          </div>

          {tarefas.length === 0 ? (
            <div className="estado-vazio">
              <span>☷</span>
              <strong>Nenhuma tarefa encontrada</strong>
              <p>Crie sua primeira tarefa para começar.</p>
            </div>
          ) : (
            <div className="tabela-conteiner">
              <table>
                <thead>
                  <tr>
                    <th>Tarefa</th>
                    <th>Operação</th>
                    <th>Estado</th>
                    <th>Criação</th>
                    <th></th>
                  </tr>
                </thead>
                <tbody>
                  {tarefas.map(tarefa => (
                    <tr key={tarefa.id}>
                      <td>
                        <strong>#{tarefa.id.slice(0, 8)}</strong>
                        <small>{tarefa.input_text.slice(0, 48)}{tarefa.input_text.length > 48 ? '...' : ''}</small>
                      </td>
                      <td>{operacoes.find(o => o.valor === tarefa.operation)?.nome}</td>
                      <td>
                        <span className={`estado estado-${tarefa.status}`}>
                          {nomesEstados[tarefa.status]}
                        </span>
                      </td>
                      <td>{formatarData(tarefa.created_at)}</td>
                      <td>
                        <button className="botao-detalhes" onClick={() => definirSelecionada(tarefa.id)}>
                          Detalhes
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        {tarefaSelecionada && (
          <section className="painel-resultado">
            <div className="titulo-secao">
              <div>
                <span className="sobretitulo">RESULTADO</span>
                <h2>Detalhes da tarefa</h2>
              </div>
              <button className="botao-atualizar" onClick={() => definirSelecionada(null)}>Fechar ×</button>
            </div>

            <div className="detalhe-identificador">
              <span>Identificador</span>
              <code>{tarefaSelecionada.id}</code>
            </div>
            <div className="detalhe-identificador">
              <span>Estado</span>
              <strong>{nomesEstados[tarefaSelecionada.status]}</strong>
            </div>
            <div className="resultado-conteudo">
              <strong>Resultado do processamento</strong>
              {tarefaSelecionada.status === 'completed' ? (
                <pre>{tarefaSelecionada.result || 'Processamento concluído sem resultado textual.'}</pre>
              ) : tarefaSelecionada.status === 'failed' ? (
                <pre>{tarefaSelecionada.result || 'A tarefa não pôde ser concluída.'}</pre>
              ) : (
                <p>Aguardando conclusão do processamento...</p>
              )}
            </div>
            <small className="data-atualizacao">Última atualização: {formatarData(tarefaSelecionada.updated_at)}</small>
          </section>
        )}

        <footer>
          TaskFlow AWS · Processamento distribuído com Python, FastAPI, Amazon SQS e SQLite.
        </footer>
      </section>
    </main>
  )
}

export default App
