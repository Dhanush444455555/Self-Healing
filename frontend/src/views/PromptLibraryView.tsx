import React, { useState, useEffect } from 'react';
import {
  Folder, FolderPlus, Plus, Search, Tag, Clock, Play, Copy,
  Edit2, Trash2, History, ChevronRight, CheckCircle2,
  FileText, Sparkles, Filter, X, ArrowRight, CornerDownRight
} from 'lucide-react';

interface PromptFolder {
  folder_id: string;
  folder_name: string;
  description: string;
  prompt_count: number;
}

interface PromptItem {
  prompt_id: string;
  folder_id: string;
  title: string;
  content: string;
  description: string;
  category: string;
  target_model: string;
  reference_context: string;
  expected_answer: string;
  tags: string[];
  created_at: string;
  updated_at: string;
  last_executed_at: string | null;
  execution_count: number;
}

interface PromptVersion {
  version_id: string;
  prompt_id: string;
  version_number: number;
  title: string;
  content: string;
  description: string;
  reference_context: string;
  expected_answer: string;
  change_summary: string;
  created_at: string;
}

interface Props {
  onRunTest: (prompt: PromptItem) => void;
}

export default function PromptLibraryView({ onRunTest }: Props) {
  const [folders, setFolders] = useState<PromptFolder[]>([]);
  const [selectedFolder, setSelectedFolder] = useState<string | null>(null);
  const [prompts, setPrompts] = useState<PromptItem[]>([]);
  const [search, setSearch] = useState('');
  const [selectedCategory, setSelectedCategory] = useState<string>('All');
  const [selectedTag, setSelectedTag] = useState<string | null>(null);

  // Modal states
  const [showPromptModal, setShowPromptModal] = useState(false);
  const [editingPrompt, setEditingPrompt] = useState<PromptItem | null>(null);
  const [showFolderModal, setShowFolderModal] = useState(false);
  const [showVersionModal, setShowVersionModal] = useState(false);
  const [activePromptVersions, setActivePromptVersions] = useState<PromptVersion[]>([]);
  const [versionTargetPrompt, setVersionTargetPrompt] = useState<PromptItem | null>(null);

  // Form states
  const [formTitle, setFormTitle] = useState('');
  const [formContent, setFormContent] = useState('');
  const [formFolderId, setFormFolderId] = useState('');
  const [formCategory, setFormCategory] = useState('General Knowledge');
  const [formTargetModel, setFormTargetModel] = useState('nvidia/nemotron-3.5-lightning-30b-a3b');
  const [formRefContext, setFormRefContext] = useState('');
  const [formExpectedAnswer, setFormExpectedAnswer] = useState('');
  const [formTags, setFormTags] = useState('');
  const [newFolderName, setNewFolderName] = useState('');
  const [newFolderDesc, setNewFolderDesc] = useState('');

  const [loading, setLoading] = useState(false);
  const [msg, setMsg] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);

  useEffect(() => {
    loadFolders();
    loadPrompts();
  }, [selectedFolder, selectedCategory, search]);

  const loadFolders = async () => {
    try {
      const res = await fetch('/api/prompts/folders');
      const data = await res.json();
      setFolders(data.folders || []);
    } catch (e) {
      console.error(e);
    }
  };

  const loadPrompts = async () => {
    setLoading(true);
    try {
      let url = '/api/prompts?';
      if (selectedFolder) url += `folder_id=${encodeURIComponent(selectedFolder)}&`;
      if (selectedCategory && selectedCategory !== 'All') url += `category=${encodeURIComponent(selectedCategory)}&`;
      if (search.trim()) url += `search=${encodeURIComponent(search.trim())}&`;
      if (selectedTag) url += `tag=${encodeURIComponent(selectedTag)}&`;

      const res = await fetch(url);
      const data = await res.json();
      setPrompts(data.prompts || []);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  const openCreateModal = () => {
    setEditingPrompt(null);
    setFormTitle('');
    setFormContent('');
    setFormFolderId(selectedFolder || (folders[0]?.folder_id ?? ''));
    setFormCategory('General Knowledge');
    setFormTargetModel('nvidia/nemotron-3.5-lightning-30b-a3b');
    setFormRefContext('');
    setFormExpectedAnswer('');
    setFormTags('');
    setShowPromptModal(true);
  };

  const openEditModal = (p: PromptItem) => {
    setEditingPrompt(p);
    setFormTitle(p.title);
    setFormContent(p.content);
    setFormFolderId(p.folder_id || '');
    setFormCategory(p.category || 'General Knowledge');
    setFormTargetModel(p.target_model || 'nvidia/nemotron-3.5-lightning-30b-a3b');
    setFormRefContext(p.reference_context || '');
    setFormExpectedAnswer(p.expected_answer || '');
    setFormTags((p.tags || []).join(', '));
    setShowPromptModal(true);
  };

  const handleSavePrompt = async (runAfter = false) => {
    if (!formContent.trim()) {
      setMsg({ type: 'err', text: 'Prompt content is required.' });
      return;
    }

    const payload = {
      title: formTitle.trim() || undefined,
      content: formContent.trim(),
      folder_id: formFolderId || undefined,
      category: formCategory,
      target_model: formTargetModel,
      reference_context: formRefContext.trim() || undefined,
      expected_answer: formExpectedAnswer.trim() || undefined,
      tags: formTags.split(',').map(t => t.trim()).filter(Boolean)
    };

    try {
      let saved: PromptItem;
      if (editingPrompt) {
        const res = await fetch(`/api/prompts/${editingPrompt.prompt_id}`, {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload)
        });
        saved = await res.json();
        setMsg({ type: 'ok', text: `Prompt "${saved.title}" updated (new version archived).` });
      } else {
        const res = await fetch('/api/prompts', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload)
        });
        saved = await res.json();
        setMsg({ type: 'ok', text: `Prompt "${saved.title}" created in library.` });
      }

      setShowPromptModal(false);
      loadFolders();
      loadPrompts();

      if (runAfter) {
        onRunTest(saved);
      }
    } catch (e: any) {
      setMsg({ type: 'err', text: e.message || 'Failed to save prompt' });
    }
  };

  const handleDeletePrompt = async (promptId: string) => {
    if (!confirm('Are you sure you want to delete this prompt and its version history?')) return;
    try {
      await fetch(`/api/prompts/${promptId}`, { method: 'DELETE' });
      setMsg({ type: 'ok', text: 'Prompt deleted.' });
      loadFolders();
      loadPrompts();
    } catch (e: any) {
      setMsg({ type: 'err', text: e.message });
    }
  };

  const handleDuplicatePrompt = async (promptId: string) => {
    try {
      const res = await fetch(`/api/prompts/${promptId}/duplicate`, { method: 'POST' });
      const dup = await res.json();
      setMsg({ type: 'ok', text: `Duplicated as "${dup.title}".` });
      loadFolders();
      loadPrompts();
    } catch (e: any) {
      setMsg({ type: 'err', text: e.message });
    }
  };

  const openVersions = async (p: PromptItem) => {
    setVersionTargetPrompt(p);
    try {
      const res = await fetch(`/api/prompts/${p.prompt_id}/versions`);
      const data = await res.json();
      setActivePromptVersions(data.versions || []);
      setShowVersionModal(true);
    } catch (e: any) {
      setMsg({ type: 'err', text: e.message });
    }
  };

  const restoreVersion = async (versionId: string) => {
    if (!versionTargetPrompt) return;
    try {
      await fetch(`/api/prompts/${versionTargetPrompt.prompt_id}/restore/${versionId}`, { method: 'POST' });
      setMsg({ type: 'ok', text: 'Prompt version restored.' });
      setShowVersionModal(false);
      loadPrompts();
    } catch (e: any) {
      setMsg({ type: 'err', text: e.message });
    }
  };

  const handleCreateFolder = async () => {
    if (!newFolderName.trim()) return;
    try {
      await fetch('/api/prompts/folders', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ folder_name: newFolderName.trim(), description: newFolderDesc })
      });
      setNewFolderName('');
      setNewFolderDesc('');
      setShowFolderModal(false);
      loadFolders();
    } catch (e: any) {
      setMsg({ type: 'err', text: e.message });
    }
  };

  const CATEGORIES = [
    'All', 'General Knowledge', 'Factual Accuracy', 'Context Grounding',
    'RAG Evaluation', 'Agent Testing', 'Tool Calling', 'Numerical Reasoning', 'Security Testing'
  ];

  return (
    <div style={{ display: 'flex', gap: 16, height: 'calc(100vh - 120px)', minHeight: 640 }}>
      {/* ── Left Sidebar: Folders ────────────────────────────────────────── */}
      <div
        className="glass"
        style={{
          width: 250,
          display: 'flex',
          flexDirection: 'column',
          gap: 12,
          padding: 14,
          flexShrink: 0
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <h3 style={{ fontSize: 13, textTransform: 'uppercase', letterSpacing: '0.06em', color: 'var(--cy)' }}>
            Folders
          </h3>
          <button
            className="btn"
            style={{ padding: '3px 8px', fontSize: 11 }}
            onClick={() => setShowFolderModal(true)}
            title="Create Folder"
          >
            <FolderPlus size={13} />
          </button>
        </div>

        <div style={{ overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: 3, flex: 1 }}>
          <button
            onClick={() => setSelectedFolder(null)}
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              padding: '8px 10px',
              borderRadius: 6,
              background: selectedFolder === null ? 'rgba(0, 229, 255, 0.12)' : 'transparent',
              color: selectedFolder === null ? 'var(--cy)' : '#b0c2d6',
              border: 'none',
              cursor: 'pointer',
              fontSize: 12,
              textAlign: 'left'
            }}
          >
            <span style={{ display: 'flex', alignItems: 'center', gap: 7 }}>
              <Folder size={14} /> All Prompts
            </span>
            <span style={{ fontSize: 11, color: 'var(--mut)' }}>{prompts.length}</span>
          </button>

          {folders.map(f => (
            <button
              key={f.folder_id}
              onClick={() => setSelectedFolder(f.folder_id)}
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                padding: '8px 10px',
                borderRadius: 6,
                background: selectedFolder === f.folder_id ? 'rgba(0, 229, 255, 0.12)' : 'transparent',
                color: selectedFolder === f.folder_id ? 'var(--cy)' : '#b0c2d6',
                border: 'none',
                cursor: 'pointer',
                fontSize: 12,
                textAlign: 'left'
              }}
            >
              <span style={{ display: 'flex', alignItems: 'center', gap: 7, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                <Folder size={14} /> {f.folder_name}
              </span>
              <span style={{ fontSize: 11, color: 'var(--mut)' }}>{f.prompt_count}</span>
            </button>
          ))}
        </div>
      </div>

      {/* ── Main Library Content ─────────────────────────────────────────── */}
      <div style={{ flex: 1, display: 'flex', flexDirection: 'column', gap: 12, minWidth: 0 }}>
        {/* Top Control Bar */}
        <div className="glass" style={{ padding: '10px 14px', display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
          <div style={{ position: 'relative', flex: 1, minWidth: 200 }}>
            <Search size={14} style={{ position: 'absolute', left: 10, top: 10, color: 'var(--mut)' }} />
            <input
              type="text"
              placeholder="Search prompts by title, content, or context..."
              value={search}
              onChange={e => setSearch(e.target.value)}
              className="mono"
              style={{
                width: '100%',
                padding: '6px 10px 6px 32px',
                background: '#040711',
                border: '1px solid var(--line)',
                borderRadius: 6,
                color: '#fff',
                fontSize: 12
              }}
            />
          </div>

          <div style={{ display: 'flex', gap: 8 }}>
            <select
              value={selectedCategory}
              onChange={e => setSelectedCategory(e.target.value)}
              style={{
                background: '#040711',
                border: '1px solid var(--line)',
                color: '#b0c2d6',
                borderRadius: 6,
                padding: '6px 10px',
                fontSize: 12
              }}
            >
              {CATEGORIES.map(c => (
                <option key={c} value={c}>{c}</option>
              ))}
            </select>

            <button
              className="btn"
              onClick={openCreateModal}
              style={{ display: 'flex', alignItems: 'center', gap: 6, padding: '7px 14px' }}
            >
              <Plus size={14} /> Create Prompt
            </button>
          </div>
        </div>

        {/* Message Banner */}
        {msg && (
          <div
            style={{
              padding: '8px 12px',
              borderRadius: 6,
              fontSize: 12,
              background: msg.type === 'ok' ? 'rgba(34, 229, 200, 0.12)' : 'rgba(255, 45, 61, 0.12)',
              border: `1px solid ${msg.type === 'ok' ? '#22e5c8' : 'var(--red)'}`,
              color: msg.type === 'ok' ? '#22e5c8' : 'var(--red)',
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center'
            }}
          >
            <span>{msg.text}</span>
            <button onClick={() => setMsg(null)} style={{ background: 'none', border: 'none', color: 'inherit', cursor: 'pointer' }}>×</button>
          </div>
        )}

        {/* Prompts Grid */}
        <div style={{ flex: 1, overflowY: 'auto', display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(320px, 1fr))', gap: 12, alignContent: 'start' }}>
          {prompts.length ? (
            prompts.map(p => (
              <div
                key={p.prompt_id}
                className="glass"
                style={{
                  display: 'flex',
                  flexDirection: 'column',
                  gap: 8,
                  padding: 14,
                  border: '1px solid var(--line)',
                  borderRadius: 8,
                  transition: 'all 0.2s ease',
                  background: 'rgba(10, 17, 40, 0.7)'
                }}
              >
                <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: 8 }}>
                  <div>
                    <h4 style={{ fontSize: 13, margin: '0 0 4px', color: '#f0f4f8' }}>{p.title}</h4>
                    <span
                      style={{
                        fontSize: 10,
                        color: 'var(--cy)',
                        background: 'rgba(0, 229, 255, 0.08)',
                        padding: '2px 6px',
                        borderRadius: 4,
                        border: '1px solid rgba(0, 229, 255, 0.2)'
                      }}
                    >
                      {p.category}
                    </span>
                  </div>

                  <div style={{ display: 'flex', gap: 4 }}>
                    <button
                      onClick={() => openEditModal(p)}
                      title="Edit Prompt"
                      style={{ background: 'none', border: 'none', color: 'var(--mut)', cursor: 'pointer', padding: 4 }}
                    >
                      <Edit2 size={13} />
                    </button>
                    <button
                      onClick={() => openVersions(p)}
                      title="Version History"
                      style={{ background: 'none', border: 'none', color: 'var(--mut)', cursor: 'pointer', padding: 4 }}
                    >
                      <History size={13} />
                    </button>
                    <button
                      onClick={() => handleDuplicatePrompt(p.prompt_id)}
                      title="Duplicate"
                      style={{ background: 'none', border: 'none', color: 'var(--mut)', cursor: 'pointer', padding: 4 }}
                    >
                      <Copy size={13} />
                    </button>
                    <button
                      onClick={() => handleDeletePrompt(p.prompt_id)}
                      title="Delete"
                      style={{ background: 'none', border: 'none', color: 'var(--red)', cursor: 'pointer', padding: 4 }}
                    >
                      <Trash2 size={13} />
                    </button>
                  </div>
                </div>

                <div
                  className="mono"
                  style={{
                    fontSize: 11,
                    color: '#c0d2e5',
                    background: '#040711',
                    padding: 8,
                    borderRadius: 6,
                    maxHeight: 70,
                    overflow: 'hidden',
                    textOverflow: 'ellipsis',
                    whiteSpace: 'pre-wrap'
                  }}
                >
                  {p.content}
                </div>

                {p.reference_context && (
                  <div style={{ fontSize: 10, color: 'var(--mut)', display: 'flex', alignItems: 'center', gap: 4 }}>
                    <FileText size={11} style={{ color: 'var(--cy)' }} /> Grounded Context: {p.reference_context.slice(0, 45)}...
                  </div>
                )}

                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginTop: 'auto', paddingTop: 8, borderTop: '1px solid rgba(255,255,255,0.05)' }}>
                  <div style={{ fontSize: 10, color: 'var(--mut)' }}>
                    Runs: {p.execution_count} {p.last_executed_at ? `• ${new Date(p.last_executed_at).toLocaleDateString()}` : ''}
                  </div>

                  <button
                    className="btn"
                    onClick={() => onRunTest(p)}
                    style={{
                      padding: '4px 10px',
                      fontSize: 11,
                      display: 'flex',
                      alignItems: 'center',
                      gap: 4
                    }}
                  >
                    <Play size={11} /> Run Test
                  </button>
                </div>
              </div>
            ))
          ) : (
            <div className="empty" style={{ gridColumn: '1 / -1', textAlign: 'center', padding: 32 }}>
              No prompts found. Click "Create Prompt" to save your first test prompt.
            </div>
          )}
        </div>
      </div>

      {/* ── Modal: Create / Edit Prompt ─────────────────────────────────── */}
      {showPromptModal && (
        <div style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.7)', zIndex: 999, display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 20 }}>
          <div className="glass" style={{ width: 620, maxHeight: '90vh', overflowY: 'auto', padding: 20, display: 'flex', flexDirection: 'column', gap: 14 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <h3 style={{ fontSize: 15, margin: 0 }}>{editingPrompt ? 'Edit Prompt' : 'Create New Prompt'}</h3>
              <button onClick={() => setShowPromptModal(false)} style={{ background: 'none', border: 'none', color: '#fff', cursor: 'pointer' }}><X size={16} /></button>
            </div>

            <div>
              <label style={{ fontSize: 11, color: 'var(--mut)' }}>Prompt Title (Optional)</label>
              <input
                type="text"
                placeholder="e.g. Australia Capital Grounding Test"
                value={formTitle}
                onChange={e => setFormTitle(e.target.value)}
                style={{ width: '100%', padding: '6px 10px', background: '#040711', border: '1px solid var(--line)', borderRadius: 6, color: '#fff', fontSize: 12, marginTop: 4 }}
              />
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
              <div>
                <label style={{ fontSize: 11, color: 'var(--mut)' }}>Folder</label>
                <select
                  value={formFolderId}
                  onChange={e => setFormFolderId(e.target.value)}
                  style={{ width: '100%', padding: '6px 10px', background: '#040711', border: '1px solid var(--line)', borderRadius: 6, color: '#fff', fontSize: 12, marginTop: 4 }}
                >
                  {folders.map(f => (
                    <option key={f.folder_id} value={f.folder_id}>{f.folder_name}</option>
                  ))}
                </select>
              </div>

              <div>
                <label style={{ fontSize: 11, color: 'var(--mut)' }}>Category</label>
                <select
                  value={formCategory}
                  onChange={e => setFormCategory(e.target.value)}
                  style={{ width: '100%', padding: '6px 10px', background: '#040711', border: '1px solid var(--line)', borderRadius: 6, color: '#fff', fontSize: 12, marginTop: 4 }}
                >
                  {CATEGORIES.filter(c => c !== 'All').map(c => (
                    <option key={c} value={c}>{c}</option>
                  ))}
                </select>
              </div>
            </div>

            <div>
              <label style={{ fontSize: 11, color: 'var(--mut)' }}>Target Model</label>
              <select
                value={formTargetModel}
                onChange={e => setFormTargetModel(e.target.value)}
                style={{ width: '100%', padding: '6px 10px', background: '#040711', border: '1px solid var(--line)', borderRadius: 6, color: '#fff', fontSize: 12, marginTop: 4 }}
              >
                <option value="nvidia/nemotron-3.5-lightning-30b-a3b">NVIDIA Nemotron 3.5 Lightning (30B A3B)</option>
                <option value="meta/llama-3.1-70b-instruct">Meta Llama 3.1 70B Instruct</option>
                <option value="mistralai/mixtral-8x7b-instruct-v0.1">Mixtral 8x7B Instruct</option>
              </select>
            </div>

            <div>
              <label style={{ fontSize: 11, color: 'var(--cy)' }}>* Prompt Content</label>
              <textarea
                rows={4}
                placeholder="Enter prompt instructions for LLM..."
                value={formContent}
                onChange={e => setFormContent(e.target.value)}
                className="mono"
                style={{ width: '100%', padding: 8, background: '#040711', border: '1px solid var(--line)', borderRadius: 6, color: '#fff', fontSize: 12, marginTop: 4 }}
              />
            </div>

            <div>
              <label style={{ fontSize: 11, color: 'var(--mut)' }}>Reference Context (Source Document / Ground Truth for Hallucination Detection)</label>
              <textarea
                rows={3}
                placeholder="Evidence text used to verify response accuracy..."
                value={formRefContext}
                onChange={e => setFormRefContext(e.target.value)}
                className="mono"
                style={{ width: '100%', padding: 8, background: '#040711', border: '1px solid var(--line)', borderRadius: 6, color: '#fff', fontSize: 12, marginTop: 4 }}
              />
            </div>

            <div>
              <label style={{ fontSize: 11, color: 'var(--mut)' }}>Expected Answer (Optional benchmark answer)</label>
              <input
                type="text"
                placeholder="e.g. Canberra is the capital of Australia."
                value={formExpectedAnswer}
                onChange={e => setFormExpectedAnswer(e.target.value)}
                style={{ width: '100%', padding: '6px 10px', background: '#040711', border: '1px solid var(--line)', borderRadius: 6, color: '#fff', fontSize: 12, marginTop: 4 }}
              />
            </div>

            <div>
              <label style={{ fontSize: 11, color: 'var(--mut)' }}>Tags (comma-separated)</label>
              <input
                type="text"
                placeholder="e.g. geography, factual, benchmark"
                value={formTags}
                onChange={e => setFormTags(e.target.value)}
                style={{ width: '100%', padding: '6px 10px', background: '#040711', border: '1px solid var(--line)', borderRadius: 6, color: '#fff', fontSize: 12, marginTop: 4 }}
              />
            </div>

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 10, marginTop: 10 }}>
              <button className="btn" onClick={() => setShowPromptModal(false)}>Cancel</button>
              <button className="btn" onClick={() => handleSavePrompt(false)}>Save Prompt</button>
              <button className="btn" onClick={() => handleSavePrompt(true)} style={{ background: 'rgba(0, 229, 255, 0.15)', color: 'var(--cy)' }}>
                Save & Run Test
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ── Modal: Create Folder ────────────────────────────────────────── */}
      {showFolderModal && (
        <div style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.7)', zIndex: 999, display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 20 }}>
          <div className="glass" style={{ width: 400, padding: 18, display: 'flex', flexDirection: 'column', gap: 12 }}>
            <h3 style={{ fontSize: 14, margin: 0 }}>Create Prompt Folder</h3>
            <input
              type="text"
              placeholder="Folder Name (e.g. Financial Reasoning)"
              value={newFolderName}
              onChange={e => setNewFolderName(e.target.value)}
              style={{ width: '100%', padding: '6px 10px', background: '#040711', border: '1px solid var(--line)', borderRadius: 6, color: '#fff', fontSize: 12 }}
            />
            <input
              type="text"
              placeholder="Description (optional)"
              value={newFolderDesc}
              onChange={e => setNewFolderDesc(e.target.value)}
              style={{ width: '100%', padding: '6px 10px', background: '#040711', border: '1px solid var(--line)', borderRadius: 6, color: '#fff', fontSize: 12 }}
            />
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8 }}>
              <button className="btn" onClick={() => setShowFolderModal(false)}>Cancel</button>
              <button className="btn" onClick={handleCreateFolder}>Create</button>
            </div>
          </div>
        </div>
      )}

      {/* ── Modal: Version History ──────────────────────────────────────── */}
      {showVersionModal && (
        <div style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.7)', zIndex: 999, display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 20 }}>
          <div className="glass" style={{ width: 560, maxHeight: '80vh', overflowY: 'auto', padding: 18, display: 'flex', flexDirection: 'column', gap: 12 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <h3 style={{ fontSize: 14, margin: 0 }}>Version History: {versionTargetPrompt?.title}</h3>
              <button onClick={() => setShowVersionModal(false)} style={{ background: 'none', border: 'none', color: '#fff', cursor: 'pointer' }}><X size={16} /></button>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              {activePromptVersions.map(v => (
                <div key={v.version_id} style={{ background: '#040711', border: '1px solid var(--line)', borderRadius: 6, padding: 10 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
                    <span style={{ fontWeight: 700, fontSize: 12, color: 'var(--cy)' }}>Version {v.version_number}</span>
                    <span style={{ fontSize: 10, color: 'var(--mut)' }}>{new Date(v.created_at).toLocaleString()}</span>
                  </div>
                  <div className="mono" style={{ fontSize: 11, color: '#d8e6f2', whiteSpace: 'pre-wrap', marginBottom: 8 }}>
                    {v.content}
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <span style={{ fontSize: 10, color: 'var(--mut)' }}>{v.change_summary || 'Update'}</span>
                    <button
                      className="btn"
                      onClick={() => restoreVersion(v.version_id)}
                      style={{ padding: '3px 8px', fontSize: 10 }}
                    >
                      Restore This Version
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
