import React, { useState, useEffect, useRef } from 'react';
import { useSelector, useDispatch } from 'react-redux';
import { 
  User, Calendar, Clock, Users, FileText, Smile, Meh, Frown,
  Plus, Search, Database, Cpu, History, Edit2, CheckCircle, RefreshCw, Send, Mic, Play, Sun, Moon
} from 'lucide-react';
import { 
  fetchHCPs, fetchMaterials, fetchInteractions, submitInteraction, editInteraction,
  sendChatMessage, triggerVoiceTranscribe, updateField, clearForm, setEditingInteraction, toggleMaterial
} from './store';

function App() {
  const dispatch = useDispatch();
  const form = useSelector(state => state.form);
  const hcps = useSelector(state => state.hcp.list);
  const materials = useSelector(state => state.materials.list);
  const chat = useSelector(state => state.chat);
  const interactions = useSelector(state => state.interactions.list);
  
  // Local UI State
  const [theme, setTheme] = useState(localStorage.getItem('theme') || 'dark');
  const [chatInput, setChatInput] = useState('');
  const [hcpSearch, setHcpSearch] = useState('');
  const [showHcpDropdown, setShowHcpDropdown] = useState(false);
  const [voiceConsent, setVoiceConsent] = useState(false);
  const [showConsentModal, setShowConsentModal] = useState(false);
  const [isRecording, setIsRecording] = useState(false);
  const [showHistory, setShowHistory] = useState(false);
  
  const chatFeedRef = useRef(null);

  // Apply Theme Effect
  useEffect(() => {
    if (theme === 'light') {
      document.body.classList.add('light-theme');
    } else {
      document.body.classList.remove('light-theme');
    }
    localStorage.setItem('theme', theme);
  }, [theme]);

  const toggleTheme = () => {
    setTheme(theme === 'dark' ? 'light' : 'dark');
  };

  // Load Initial Data
  useEffect(() => {
    dispatch(fetchHCPs());
    dispatch(fetchMaterials());
    dispatch(fetchInteractions());
  }, [dispatch]);

  // Scroll Chat to Bottom
  useEffect(() => {
    if (chatFeedRef.current) {
      chatFeedRef.current.scrollTop = chatFeedRef.current.scrollHeight;
    }
  }, [chat.messages, chat.loading]);

  // HCP Autocomplete handler
  const handleHcpSearchChange = (e) => {
    const val = e.target.value;
    setHcpSearch(val);
    dispatch(updateField({ field: 'hcp_name', value: val }));
    dispatch(fetchHCPs(val));
    setShowHcpDropdown(true);
  };

  const handleSelectHcp = (hcp) => {
    dispatch(updateField({ field: 'hcp_id', value: hcp.id }));
    dispatch(updateField({ field: 'hcp_name', value: hcp.name }));
    setHcpSearch(hcp.name);
    setShowHcpDropdown(false);
  };

  // Form Field change helper
  const handleFieldChange = (field, value) => {
    dispatch(updateField({ field, value }));
  };

  // Submit structured form
  const handleSubmitForm = (e) => {
    e.preventDefault();
    if (!form.hcp_name) {
      alert("Please select or type an HCP Name.");
      return;
    }

    const payload = {
      hcp_id: form.hcp_id || 1, // Fallback to seed hcp if empty
      interaction_type: form.interaction_type,
      date: form.date,
      time: form.time,
      attendees: form.attendees,
      topics_discussed: form.topics_discussed,
      sentiment: form.sentiment,
      outcomes: form.outcomes,
      follow_up_actions: form.follow_up_actions,
      material_ids: materials
        .filter(m => form.materials_shared.includes(m.name))
        .map(m => m.id),
      ai_suggestions: form.ai_suggestions
    };

    if (form.active_interaction_id) {
      // Edit mode
      dispatch(editInteraction({ id: form.active_interaction_id, formData: payload }))
        .unwrap()
        .then(() => {
          alert("Interaction updated successfully!");
          dispatch(clearForm());
          setHcpSearch('');
        });
    } else {
      // Log mode
      dispatch(submitInteraction(payload))
        .unwrap()
        .then(() => {
          alert("Interaction logged successfully!");
          dispatch(clearForm());
          setHcpSearch('');
        });
    }
  };

  // Chat message submit
  const handleSendChat = (e) => {
    e.preventDefault();
    if (!chatInput.trim()) return;
    
    const msg = chatInput;
    setChatInput('');
    dispatch(sendChatMessage(msg));
  };

  // Voice Note Transcription Consent
  const handleVoiceNoteClick = () => {
    if (!voiceConsent) {
      setShowConsentModal(true);
    } else {
      startVoiceSimulation();
    }
  };

  const confirmConsent = () => {
    setVoiceConsent(true);
    setShowConsentModal(false);
    startVoiceSimulation();
  };

  const startVoiceSimulation = () => {
    setIsRecording(true);
    // Simulate recording for 2.5 seconds
    setTimeout(() => {
      setIsRecording(false);
      dispatch(triggerVoiceTranscribe(true))
        .unwrap()
        .then((data) => {
          if (data.success && data.transcript) {
            // Auto update field and trigger search for HCP
            const text = data.transcript;
            
            // Try to extract HCP name from transcription to update the name field
            let extractedName = "";
            if (text.includes("Dr. Sarah Connor")) extractedName = "Dr. Sarah Connor";
            else if (text.includes("Dr. Rajesh Sharma")) extractedName = "Dr. Rajesh Sharma";
            else if (text.includes("Dr. Amanda Wall")) extractedName = "Dr. Amanda Wall";

            if (extractedName) {
              setHcpSearch(extractedName);
              const foundHcp = hcps.find(h => h.name.toLowerCase().includes(extractedName.toLowerCase()));
              if (foundHcp) {
                dispatch(updateField({ field: 'hcp_id', value: foundHcp.id }));
                dispatch(updateField({ field: 'hcp_name', value: foundHcp.name }));
              } else {
                dispatch(updateField({ field: 'hcp_name', value: extractedName }));
              }
            }
          }
        });
    }, 2500);
  };

  // Click Suggestion to Add to Follow-up Actions
  const handleAddSuggestion = (sugText) => {
    const currentActions = form.follow_up_actions;
    const newActions = currentActions 
      ? `${currentActions}\n- ${sugText}`
      : `- ${sugText}`;
    handleFieldChange('follow_up_actions', newActions);
  };

  // Load interaction into form for editing
  const handleLoadEdit = (inter) => {
    dispatch(setEditingInteraction(inter));
    setHcpSearch(inter.hcp_name || '');
    setShowHistory(false);
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', minHeight: '100vh' }}>
      {/* Header */}
      <header className="app-header">
        <div className="brand-section">
          <div className="brand-icon">
            <Cpu size={24} />
          </div>
          <div>
            <h1 className="brand-name">Aethera CRM</h1>
            <p style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>AI-First Healthcare Professional Module</p>
          </div>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
          <button 
            type="button"
            onClick={toggleTheme} 
            className="btn btn-secondary" 
            style={{ 
              padding: '0', 
              borderRadius: '50%', 
              width: '36px', 
              height: '36px', 
              display: 'flex', 
              alignItems: 'center', 
              justifyContent: 'center', 
              cursor: 'pointer',
              border: '1px solid var(--glass-border)',
              background: 'var(--indicator-pill-bg)'
            }}
            title="Toggle Light/Dark Mode"
          >
            {theme === 'dark' ? <Sun size={18} style={{ color: 'var(--sentiment-neu)' }} /> : <Moon size={18} style={{ color: 'var(--accent-purple)' }} />}
          </button>
          <div className="api-key-indicator" style={{ background: 'var(--indicator-pill-bg)' }}>
            <div className="dot"></div>
            <span>LangGraph AI Engine Connected</span>
          </div>
        </div>
      </header>

      {/* Main Dashboard */}
      <main className="dashboard">
        {/* Left Column: Form & History */}
        <section className="panel" style={{ flex: showHistory ? '0.4' : '1' }}>
          <div className="panel-header">
            <h2 className="panel-title">
              <Database size={20} />
              {form.active_interaction_id ? 'Edit Logged HCP Interaction' : 'Log HCP Interaction'}
            </h2>
            <button 
              className="btn btn-secondary" 
              style={{ padding: '0.4rem 1rem', fontSize: '0.8rem' }}
              onClick={() => setShowHistory(!showHistory)}
            >
              <History size={14} style={{ marginRight: '4px' }} />
              {showHistory ? 'Show Form' : 'View History'}
            </button>
          </div>

          {!showHistory ? (
            <form onSubmit={handleSubmitForm} className="panel-body">
              <div className="form-grid">
                {/* HCP Name */}
                <div className="form-group full-width autocomplete-container">
                  <label htmlFor="hcpName">HCP Name</label>
                  <div style={{ position: 'relative' }}>
                    <Search size={18} style={{ position: 'absolute', left: '12px', top: '50%', transform: 'translateY(-50%)', color: 'var(--text-muted)' }} />
                    <input 
                      id="hcpName"
                      type="text" 
                      placeholder="Search or select HCP..." 
                      style={{ paddingLeft: '2.5rem' }}
                      value={hcpSearch}
                      onChange={handleHcpSearchChange}
                      onFocus={() => setShowHcpDropdown(true)}
                    />
                  </div>
                  {showHcpDropdown && hcps.length > 0 && (
                    <div className="autocomplete-dropdown">
                      {hcps.map(hcp => (
                        <div 
                          key={hcp.id} 
                          className="autocomplete-item"
                          onClick={() => handleSelectHcp(hcp)}
                        >
                          <strong style={{ color: 'white' }}>{hcp.name}</strong> - <span style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>{hcp.specialty} ({hcp.clinic_address})</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {/* Interaction Type */}
                <div className="form-group">
                  <label htmlFor="interType">Interaction Type</label>
                  <select 
                    id="interType"
                    value={form.interaction_type} 
                    onChange={(e) => handleFieldChange('interaction_type', e.target.value)}
                  >
                    <option value="Meeting">Meeting</option>
                    <option value="Call">Call</option>
                    <option value="Email">Email</option>
                    <option value="Event">Event</option>
                  </select>
                </div>

                {/* Date & Time */}
                <div className="form-group" style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.5rem' }}>
                  <div>
                    <label htmlFor="date">Date</label>
                    <input 
                      id="date"
                      type="date" 
                      value={form.date} 
                      onChange={(e) => handleFieldChange('date', e.target.value)}
                    />
                  </div>
                  <div>
                    <label htmlFor="time">Time</label>
                    <input 
                      id="time"
                      type="time" 
                      value={form.time} 
                      onChange={(e) => handleFieldChange('time', e.target.value)}
                    />
                  </div>
                </div>

                {/* Attendees */}
                <div className="form-group full-width">
                  <label htmlFor="attendees">Attendees</label>
                  <input 
                    id="attendees"
                    type="text" 
                    placeholder="Enter names, comma-separated" 
                    value={form.attendees} 
                    onChange={(e) => handleFieldChange('attendees', e.target.value)}
                  />
                </div>

                {/* Topics Discussed */}
                <div className="form-group full-width">
                  <label htmlFor="topics">Topics Discussed</label>
                  <textarea 
                    id="topics"
                    rows="3" 
                    placeholder="Enter discussion details..." 
                    value={form.topics_discussed} 
                    onChange={(e) => handleFieldChange('topics_discussed', e.target.value)}
                  />
                  
                  {/* Voice Summarizer */}
                  <div style={{ marginTop: '0.5rem' }}>
                    <button 
                      type="button" 
                      className={`voice-btn ${isRecording ? 'recording' : ''}`}
                      onClick={handleVoiceNoteClick}
                    >
                      <Mic size={16} />
                      {isRecording ? 'Recording Voice Note...' : 'Summarize from Voice Note (Requires Consent)'}
                    </button>
                  </div>
                </div>

                {/* Materials Shared */}
                <div className="form-group full-width">
                  <label>Materials Shared / Samples Distributed</label>
                  <div className="materials-grid">
                    {materials.map(mat => (
                      <div 
                        key={mat.id} 
                        className={`material-card ${form.materials_shared.includes(mat.name) ? 'selected' : ''}`}
                        onClick={() => dispatch(toggleMaterial(mat.name))}
                      >
                        <span>{mat.name}</span>
                        <span style={{ fontSize: '0.7rem', color: 'var(--text-secondary)' }}>{mat.type}</span>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Sentiment */}
                <div className="form-group full-width">
                  <label>Observed/Inferred HCP Sentiment</label>
                  <div className="sentiment-group">
                    <label className={`sentiment-label positive ${form.sentiment === 'Positive' ? 'selected' : ''}`}>
                      <input 
                        type="radio" 
                        name="sentiment" 
                        value="Positive"
                        checked={form.sentiment === 'Positive'}
                        onChange={() => handleFieldChange('sentiment', 'Positive')}
                      />
                      <Smile size={18} />
                      Positive
                    </label>
                    <label className={`sentiment-label neutral ${form.sentiment === 'Neutral' ? 'selected' : ''}`}>
                      <input 
                        type="radio" 
                        name="sentiment" 
                        value="Neutral"
                        checked={form.sentiment === 'Neutral'}
                        onChange={() => handleFieldChange('sentiment', 'Neutral')}
                      />
                      <Meh size={18} />
                      Neutral
                    </label>
                    <label className={`sentiment-label negative ${form.sentiment === 'Negative' ? 'selected' : ''}`}>
                      <input 
                        type="radio" 
                        name="sentiment" 
                        value="Negative"
                        checked={form.sentiment === 'Negative'}
                        onChange={() => handleFieldChange('sentiment', 'Negative')}
                      />
                      <Frown size={18} />
                      Negative
                    </label>
                  </div>
                </div>

                {/* Outcomes */}
                <div className="form-group full-width">
                  <label htmlFor="outcomes">Outcomes</label>
                  <textarea 
                    id="outcomes"
                    rows="2" 
                    placeholder="Key outcomes or agreements..." 
                    value={form.outcomes} 
                    onChange={(e) => handleFieldChange('outcomes', e.target.value)}
                  />
                </div>

                {/* Follow-up Actions */}
                <div className="form-group full-width">
                  <label htmlFor="followup">Follow-up Actions</label>
                  <textarea 
                    id="followup"
                    rows="2" 
                    placeholder="Enter next steps or tasks..." 
                    value={form.follow_up_actions} 
                    onChange={(e) => handleFieldChange('follow_up_actions', e.target.value)}
                  />
                </div>

                {/* AI Suggested Follow-ups */}
                {form.ai_suggestions.length > 0 && (
                  <div className="form-group full-width">
                    <label style={{ color: 'var(--accent-cyan)' }}>AI Suggested Follow-ups</label>
                    <div className="suggestions-container">
                      {form.ai_suggestions.map((sug, idx) => (
                        <div key={idx} className="suggestion-pill">
                          <span>{sug}</span>
                          <button type="button" onClick={() => handleAddSuggestion(sug)}>+ Add to Actions</button>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>

              {/* Form Buttons */}
              <div className="form-actions">
                {form.active_interaction_id && (
                  <button 
                    type="button" 
                    className="btn btn-secondary"
                    onClick={() => {
                      dispatch(clearForm());
                      setHcpSearch('');
                    }}
                  >
                    Cancel Edit
                  </button>
                )}
                <button type="submit" className="btn btn-primary">
                  <CheckCircle size={18} />
                  {form.active_interaction_id ? 'Save Changes' : 'Log Interaction'}
                </button>
              </div>
            </form>
          ) : (
            <div className="panel-body">
              <h3 style={{ marginBottom: '1rem', borderBottom: '1px solid var(--glass-border)', paddingBottom: '0.5rem' }}>Recent Interactions</h3>
              {interactions.length === 0 ? (
                <p style={{ color: 'var(--text-muted)' }}>No interactions logged yet.</p>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                  {interactions.map(item => (
                    <div key={item.id} style={{ background: 'rgba(255,255,255,0.02)', padding: '1rem', borderRadius: 'var(--radius-sm)', border: '1px solid var(--glass-border)' }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.5rem' }}>
                        <strong>{item.hcp_name || 'Dr. Sarah Connor'}</strong>
                        <span style={{ fontSize: '0.8rem', color: 'var(--accent-purple)' }}>{item.interaction_type} - {item.date}</span>
                      </div>
                      <p style={{ fontSize: '0.9rem', color: 'var(--text-secondary)' }}><strong>Topics:</strong> {item.topics_discussed}</p>
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: '0.5rem' }}>
                        <span style={{ fontSize: '0.8rem', padding: '0.2rem 0.6rem', borderRadius: '12px', background: item.sentiment === 'Positive' ? 'var(--sentiment-pos-bg)' : item.sentiment === 'Negative' ? 'var(--sentiment-neg-bg)' : 'var(--sentiment-neu-bg)', color: item.sentiment === 'Positive' ? 'var(--sentiment-pos)' : item.sentiment === 'Negative' ? 'var(--sentiment-neg)' : 'var(--sentiment-neu)' }}>
                          Sentiment: {item.sentiment || 'Neutral'}
                        </span>
                        <button 
                          className="btn btn-secondary" 
                          style={{ padding: '0.25rem 0.75rem', fontSize: '0.8rem' }}
                          onClick={() => handleLoadEdit(item)}
                        >
                          <Edit2 size={12} style={{ marginRight: '4px' }} />
                          Edit
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </section>

        {/* Right Column: AI Assistant */}
        <section className="panel">
          <div className="panel-header">
            <h2 className="panel-title">
              <Cpu size={20} />
              AI Assistant
            </h2>
            <span style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>Log interaction via chat</span>
          </div>

          <div className="chat-container">
            {/* Feed */}
            <div className="chat-feed" ref={chatFeedRef}>
              {chat.messages.map(msg => (
                <div key={msg.id} className={`chat-message ${msg.role}`}>
                  <div className="message-bubble">
                    {msg.content}
                    {msg.tool_calls && msg.tool_calls.length > 0 && (
                      <div className="message-tools">
                        {msg.tool_calls.map((toolName, idx) => (
                          <span key={idx} className="tool-badge">🔧 {toolName}</span>
                        ))}
                      </div>
                    )}
                  </div>
                  <span className="message-time">{msg.timestamp}</span>
                </div>
              ))}
              {chat.loading && (
                <div className="chat-message assistant">
                  <div className="message-bubble" style={{ background: 'rgba(255,255,255,0.03)' }}>
                    <div className="typing-indicator">
                      <span></span>
                      <span></span>
                      <span></span>
                    </div>
                  </div>
                </div>
              )}
            </div>

            {/* Input Bar */}
            <form onSubmit={handleSendChat} className="chat-input-bar">
              <div className="chat-input-container">
                <input 
                  type="text" 
                  placeholder="Describe interaction..."
                  value={chatInput}
                  onChange={(e) => setChatInput(e.target.value)}
                  disabled={chat.loading}
                />
              </div>
              <button 
                type="submit" 
                className="chat-send-btn"
                disabled={!chatInput.trim() || chat.loading}
              >
                <Send size={18} />
              </button>
            </form>
          </div>
        </section>
      </main>

      {/* Consent Modal */}
      {showConsentModal && (
        <div style={{ position: 'fixed', top: 0, left: 0, right: 0, bottom: 0, background: 'rgba(0,0,0,0.8)', display: 'flex', alignItems: 'center', justifySelf: 'center', justifyContent: 'center', zIndex: 1000 }}>
          <div className="panel" style={{ width: '450px', height: 'auto', maxWidth: '90%', padding: '2rem' }}>
            <h3 style={{ marginBottom: '1rem', color: 'white' }}>Consent for Voice Transcription</h3>
            <p style={{ color: 'var(--text-secondary)', fontSize: '0.95rem', marginBottom: '1.5rem' }}>
              We require your permission to record and process your voice note. The recorded audio will be transcribed using an AI model and used to populate the discussion summary.
            </p>
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '1rem' }}>
              <button 
                className="btn btn-secondary" 
                onClick={() => setShowConsentModal(false)}
              >
                Decline
              </button>
              <button 
                className="btn btn-primary" 
                onClick={confirmConsent}
              >
                I Consent
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default App;
