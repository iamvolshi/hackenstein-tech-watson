import { useState, useEffect, useRef } from 'react'
import { getPublicBoot, selectPersona, sendChatMessage } from './api.js'
import './App.css'

const STATUS_LABELS = {
  available: { text: 'AVAILABLE', className: 'status-available' },
  in_dev: { text: 'IN DEV', className: 'status-indev' },
  locked: { text: 'LOCKED', className: 'status-locked' },
}

const PERSONA_ART = {
  brunel: '/assets/personas/brunel-selector.png',
  psyrene: '/assets/personas/psyrene-selector.png',
  galbud: '/assets/personas/galbud-selector.png',
  chimera: '/assets/personas/chimera-selector.png',
}

const CHIMERA_URL = '/chimera/'

function PersonaCard({ persona, onSelect, disabled }) {
  const status = STATUS_LABELS[persona.status] || STATUS_LABELS.locked
  const isAvailable = persona.status === 'available'
  const artwork = PERSONA_ART[persona.persona_id]

  return (
    <button
      className={`persona-card persona-${persona.persona_id} ${persona.status}`}
      onClick={() => onSelect(persona.persona_id)}
      disabled={disabled || !isAvailable}
      aria-label={`${persona.name}: ${persona.public_label}. ${status.text}`}
    >
      {artwork && <img className="persona-art" src={artwork} alt="" aria-hidden="true" />}
      <span className="persona-shade" aria-hidden="true" />
      <span className="persona-card-content">
        <span className="persona-card-topline">
          <span className="persona-name">{persona.name}</span>
          <span className={`persona-status ${status.className}`}>{status.text}</span>
        </span>
        <span className="persona-label">{persona.public_label}</span>
      </span>
    </button>
  )
}

function MessageBubble({ msg }) {
  const isUser = msg.role === 'user'
  return (
    <div className={`message ${isUser ? 'message-user' : 'message-engine'}`}>
      <div className="message-sender">{isUser ? 'You' : 'ARCHE'}</div>
      <div className="message-text">{msg.content}</div>
    </div>
  )
}

function BootScreen({ personas, onSelect, error }) {
  return (
    <main className="boot-screen">
      <section className="boot-shell" aria-labelledby="boot-title">
        <header className="boot-header">
          <div className="boot-brand-row">
            <div className="boot-logo">ARCHEngine</div>
            <div className="system-state"><span aria-hidden="true"></span> Online</div>
          </div>
          <div className="boot-copy">
            <p className="boot-kicker">Persona Runtime</p>
            <h1 id="boot-title" className="boot-title">Choose a persona.</h1>
          </div>
        </header>

        <div className="persona-grid">
          {personas.map((p) => (
            <PersonaCard key={p.persona_id} persona={p} onSelect={onSelect} />
          ))}
        </div>

        {error && <p className="boot-error">{error}</p>}
        <p className="boot-footnote">Pre-alpha runtime</p>
      </section>
    </main>
  )
}

function ChatScreen({ personaName, messages, onSend, loading }) {
  const [input, setInput] = useState('')
  const bottomRef = useRef(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  function handleSubmit(e) {
    e.preventDefault()
    if (!input.trim() || loading) return
    onSend(input.trim())
    setInput('')
  }

  return (
    <div className="chat-screen">
      <header className="chat-header">
        <span className="chat-header-name">{personaName}</span>
        <span className="chat-header-status">online</span>
      </header>
      <div className="chat-messages">
        {messages.map((msg, i) => (
          <MessageBubble key={i} msg={msg} />
        ))}
        {loading && (
          <div className="message message-engine">
            <div className="message-sender">ARCHE</div>
            <div className="message-text typing-indicator">
              <span></span><span></span><span></span>
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>
      <form className="chat-input-area" onSubmit={handleSubmit}>
        <input
          className="chat-input"
          type="text"
          placeholder="Type a message..."
          value={input}
          onChange={(e) => setInput(e.target.value)}
          disabled={loading}
        />
        <button className="chat-send" type="submit" disabled={!input.trim() || loading}>
          Send
        </button>
      </form>
    </div>
  )
}

export default function App() {
  const [bootData, setBootData] = useState(null)
  const [personas, setPersonas] = useState([])
  const [activePersona, setActivePersona] = useState(null)
  const [sessionId, setSessionId] = useState(null)
  const [messages, setMessages] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  useEffect(() => {
    getPublicBoot()
      .then((data) => {
        setBootData(data)
        setPersonas(data.available_personas || [])
        if (data.chat_enabled && data.active_cartridge) {
          setActivePersona(data.active_cartridge)
        }
      })
      .catch((err) => setError(err.message))
  }, [])

  async function handleSelectPersona(personaId) {
    if (personaId === 'chimera') {
      window.location.assign(CHIMERA_URL)
      return
    }

    setError(null)
    try {
      const data = await selectPersona(personaId)
      if (data.error) {
        setError(data.message)
        return
      }
      setBootData(data)
      setActivePersona(data.active_cartridge)
      setMessages([
        { role: 'engine', content: `Persona ${data.active_cartridge.toUpperCase()} loaded. How can I help you?` },
      ])
    } catch (err) {
      setError(err.message)
    }
  }

  async function handleSend(input) {
    setLoading(true)
    setMessages((prev) => [...prev, { role: 'user', content: input }])
    try {
      const data = await sendChatMessage(input, sessionId)
      if (data.session_id) setSessionId(data.session_id)
      setMessages((prev) => [...prev, { role: 'engine', content: data.response || '...' }])
    } catch (err) {
      setMessages((prev) => [...prev, { role: 'engine', content: 'Something went wrong.' }])
    } finally {
      setLoading(false)
    }
  }

  if (!bootData && !error) {
    return (
      <div className="loading-screen">
        <div className="boot-logo">ARCHE</div>
        <p>Connecting...</p>
      </div>
    )
  }

  if (error && !bootData) {
    return (
      <div className="loading-screen">
        <div className="boot-logo">ARCHE</div>
        <p className="boot-error">Could not connect to ARCHEngine.</p>
        <p className="boot-error-detail">{error}</p>
      </div>
    )
  }

  if (activePersona) {
    const persona = personas.find((p) => p.persona_id === activePersona)
    return (
      <ChatScreen
        personaName={persona?.name || activePersona.toUpperCase()}
        messages={messages}
        onSend={handleSend}
        loading={loading}
      />
    )
  }

  return (
    <BootScreen
      personas={personas}
      onSelect={handleSelectPersona}
      error={error}
    />
  )
}
