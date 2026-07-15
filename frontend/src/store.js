import { configureStore, createSlice, createAsyncThunk } from '@reduxjs/toolkit';

const API_BASE = 'http://127.0.0.1:8000/api';

// Async Thunks
export const fetchHCPs = createAsyncThunk('hcp/fetchHCPs', async (query = '') => {
  const url = query ? `${API_BASE}/hcps?query=${encodeURIComponent(query)}` : `${API_BASE}/hcps`;
  const response = await fetch(url);
  return response.json();
});

export const fetchMaterials = createAsyncThunk('materials/fetchMaterials', async () => {
  const response = await fetch(`${API_BASE}/materials`);
  return response.json();
});

export const fetchInteractions = createAsyncThunk('interactions/fetchInteractions', async () => {
  const response = await fetch(`${API_BASE}/interactions`);
  return response.json();
});

export const submitInteraction = createAsyncThunk(
  'form/submitInteraction',
  async (formData, { dispatch }) => {
    // Resolve material IDs
    const response = await fetch(`${API_BASE}/interactions`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(formData),
    });
    const data = await response.json();
    dispatch(fetchInteractions());
    return data;
  }
);

export const editInteraction = createAsyncThunk(
  'form/editInteraction',
  async ({ id, formData }, { dispatch }) => {
    const response = await fetch(`${API_BASE}/interactions/${id}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(formData),
    });
    const data = await response.json();
    dispatch(fetchInteractions());
    return data;
  }
);

export const sendChatMessage = createAsyncThunk(
  'chat/sendChatMessage',
  async (message, { getState, dispatch }) => {
    const formState = getState().form;
    const response = await fetch(`${API_BASE}/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message, form_state: formState }),
    });
    const data = await response.json();
    
    // Auto-update form fields with AI extracted fields
    if (data.form_state) {
      dispatch(updateForm(data.form_state));
    }
    
    return data; // contains response, form_state, tool_calls
  }
);

export const triggerVoiceTranscribe = createAsyncThunk(
  'form/triggerVoiceTranscribe',
  async (consent) => {
    const response = await fetch(`${API_BASE}/voice-transcribe?consent=${consent}`, {
      method: 'POST',
    });
    return response.json(); // contains transcript and summary
  }
);

// Slices
const hcpSlice = createSlice({
  name: 'hcp',
  initialState: { list: [], loading: false, error: null },
  reducers: {},
  extraReducers: (builder) => {
    builder
      .addCase(fetchHCPs.pending, (state) => { state.loading = true; })
      .addCase(fetchHCPs.fulfilled, (state, action) => {
        state.loading = false;
        state.list = action.payload;
      })
      .addCase(fetchHCPs.rejected, (state, action) => {
        state.loading = false;
        state.error = action.error.message;
      });
  },
});

const materialsSlice = createSlice({
  name: 'materials',
  initialState: { list: [], loading: false },
  reducers: {},
  extraReducers: (builder) => {
    builder
      .addCase(fetchMaterials.pending, (state) => { state.loading = true; })
      .addCase(fetchMaterials.fulfilled, (state, action) => {
        state.loading = false;
        state.list = action.payload;
      });
  },
});

const initialFormState = {
  hcp_id: '',
  hcp_name: '',
  interaction_type: 'Meeting',
  date: new Date().toISOString().split('T')[0],
  time: new Date().toTimeString().split(' ')[0].substring(0, 5),
  attendees: '',
  topics_discussed: '',
  sentiment: 'Neutral',
  outcomes: '',
  follow_up_actions: '',
  materials_shared: [],
  ai_suggestions: [],
  active_interaction_id: null, // used if editing an existing logged interaction
};

const formSlice = createSlice({
  name: 'form',
  initialState: initialFormState,
  reducers: {
    updateField: (state, action) => {
      const { field, value } = action.payload;
      state[field] = value;
    },
    updateForm: (state, action) => {
      return { ...state, ...action.payload };
    },
    toggleMaterial: (state, action) => {
      const matName = action.payload;
      if (state.materials_shared.includes(matName)) {
        state.materials_shared = state.materials_shared.filter(m => m !== matName);
      } else {
        state.materials_shared.push(matName);
      }
    },
    clearForm: () => initialFormState,
    setEditingInteraction: (state, action) => {
      const inter = action.payload;
      return {
        ...state,
        hcp_id: inter.hcp_id,
        hcp_name: inter.hcp_name || '',
        interaction_type: inter.interaction_type,
        date: inter.date,
        time: inter.time,
        attendees: inter.attendees || '',
        topics_discussed: inter.topics_discussed || '',
        sentiment: inter.sentiment || 'Neutral',
        outcomes: inter.outcomes || '',
        follow_up_actions: inter.follow_up_actions || '',
        materials_shared: inter.materials_shared || [],
        ai_suggestions: inter.ai_suggestions || [],
        active_interaction_id: inter.id,
      };
    }
  },
  extraReducers: (builder) => {
    builder
      .addCase(triggerVoiceTranscribe.fulfilled, (state, action) => {
        if (action.payload.success) {
          state.topics_discussed = action.payload.transcript;
        }
      });
  }
});

const chatSlice = createSlice({
  name: 'chat',
  initialState: {
    messages: [
      {
        id: 'welcome',
        role: 'assistant',
        content: 'Hello! I am your AI CRM Assistant. You can describe an interaction with an HCP (e.g. "I just met with Dr. Sarah Connor today at 3 PM. She was positive and shared a product brochure") and I will log it for you, or ask me to search HCP details.',
        timestamp: new Date().toLocaleTimeString(),
      }
    ],
    loading: false
  },
  reducers: {
    addMessage: (state, action) => {
      state.messages.push({
        id: Math.random().toString(),
        timestamp: new Date().toLocaleTimeString(),
        ...action.payload
      });
    }
  },
  extraReducers: (builder) => {
    builder
      .addCase(sendChatMessage.pending, (state, action) => {
        state.loading = true;
        // Optimistically add user message if not already added
        state.messages.push({
          id: Math.random().toString(),
          role: 'user',
          content: action.meta.arg,
          timestamp: new Date().toLocaleTimeString(),
        });
      })
      .addCase(sendChatMessage.fulfilled, (state, action) => {
        state.loading = false;
        state.messages.push({
          id: Math.random().toString(),
          role: 'assistant',
          content: action.payload.response,
          timestamp: new Date().toLocaleTimeString(),
          tool_calls: action.payload.tool_calls
        });
      })
      .addCase(sendChatMessage.rejected, (state) => {
        state.loading = false;
        state.messages.push({
          id: Math.random().toString(),
          role: 'assistant',
          content: 'Sorry, I encountered an error communicating with the agent.',
          timestamp: new Date().toLocaleTimeString(),
        });
      });
  }
});

const interactionsSlice = createSlice({
  name: 'interactions',
  initialState: { list: [], loading: false },
  reducers: {},
  extraReducers: (builder) => {
    builder
      .addCase(fetchInteractions.pending, (state) => { state.loading = true; })
      .addCase(fetchInteractions.fulfilled, (state, action) => {
        state.loading = false;
        state.list = action.payload;
      });
  }
});

export const { updateField, updateForm, toggleMaterial, clearForm, setEditingInteraction } = formSlice.actions;
export const { addMessage } = chatSlice.actions;

// Store configuration
export const store = configureStore({
  reducer: {
    hcp: hcpSlice.reducer,
    materials: materialsSlice.reducer,
    form: formSlice.reducer,
    chat: chatSlice.reducer,
    interactions: interactionsSlice.reducer
  }
});
