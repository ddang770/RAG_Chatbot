import { useEffect, useRef, useState } from 'react';
import {
  Activity,
  ArrowLeft,
  Check,
  Database,
  Eye,
  FileText,
  FolderUp,
  Layers,
  Loader2,
  Lock,
  LogOut,
  Pencil,
  RefreshCw,
  Scissors,
  Search,
  ShieldCheck,
  Trash2,
  Upload,
  X,
} from 'lucide-react';
import AdminUsageTab from './AdminUsageTab';
import {
  adminLogin,
  adminLogout,
  adminVerifyMe,
  bulkDeleteAdminDocuments,
  deleteAdminDocument,
  getAdminDocumentChunks,
  getAdminStats,
  getStoredAdminToken,
  listAdminDocuments,
  renameAdminDocument,
  replaceAdminDocument,
  setStoredAdminToken,
  uploadAdminDocument,
  uploadAdminDocumentsBatch,
} from '../api/adminApi';
import { getApiBaseUrl } from '../api/ragApi';

const PAGE_SIZE = 15;
const ACCEPTED_FILES = '.pdf,.docx,.xlsx,.xls,.pptx';

function formatDate(value) {
  if (!value) return '—';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return String(value);
  return date.toLocaleString('vi-VN', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

function formatNumber(n) {
  return new Intl.NumberFormat('vi-VN').format(Number(n || 0));
}

function ChunksModal({ title, onClose }) {
  const [chunks, setChunks] = useState([]);
  const [total, setTotal] = useState(0);
  const [offset, setOffset] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const limit = 20;

  useEffect(() => {
    let cancelled = false;
    async function load() {
      setLoading(true);
      setError('');
      try {
        const res = await getAdminDocumentChunks(title, { limit, offset });
        if (!cancelled) {
          setChunks(res.chunks || []);
          setTotal(res.total_chunks || 0);
        }
      } catch (err) {
        if (!cancelled) setError(err.message || 'Không tải được chunks');
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    load();
    return () => {
      cancelled = true;
    };
  }, [title, offset]);

  return (
    <div className="admin-modal-backdrop" onClick={onClose}>
      <div className="admin-modal" onClick={(e) => e.stopPropagation()}>
        <header className="admin-modal-header">
          <div>
            <h3>Chi tiết Chunks — {title}</h3>
            <p className="admin-modal-sub">Tổng cộng {formatNumber(total)} đoạn văn bản đã lập chỉ mục</p>
          </div>
          <button type="button" className="chat-icon-btn" onClick={onClose} aria-label="Đóng">
            <X size={18} />
          </button>
        </header>

        <div className="admin-modal-body">
          {loading ? (
            <div className="admin-empty">
              <Loader2 size={22} className="spin" />
              <span>Đang tải danh sách chunks...</span>
            </div>
          ) : error ? (
            <div className="admin-alert error">{error}</div>
          ) : chunks.length === 0 ? (
            <div className="admin-empty">Không có dữ liệu chunk.</div>
          ) : (
            <div className="chunk-list">
              {chunks.map((chunk) => (
                <article key={chunk.id} className="chunk-card">
                  <div className="chunk-card-meta">
                    <span className="chunk-badge">Chunk #{chunk.chunk_index}</span>
                    <span>{formatNumber(chunk.char_count)} ký tự</span>
                  </div>
                  <p className="chunk-card-content">{chunk.content}</p>
                </article>
              ))}
            </div>
          )}
        </div>

        {total > limit && (
          <footer className="admin-modal-footer">
            <button
              type="button"
              className="btn-outline btn-sm"
              disabled={offset === 0 || loading}
              onClick={() => setOffset((prev) => Math.max(0, prev - limit))}
            >
              Trang trước
            </button>
            <span className="pagination-info">
              {offset + 1}–{Math.min(offset + limit, total)} / {total}
            </span>
            <button
              type="button"
              className="btn-outline btn-sm"
              disabled={offset + limit >= total || loading}
              onClick={() => setOffset((prev) => prev + limit)}
            >
              Trang sau
            </button>
          </footer>
        )}
      </div>
    </div>
  );
}

export default function AdminPage({ onNavigateHome }) {
  // Auth state
  const [authStatus, setAuthStatus] = useState('checking'); // checking | unauthenticated | authenticated
  const [adminUser, setAdminUser] = useState('');
  const [username, setUsername] = useState('admin');
  const [password, setPassword] = useState('');
  const [loginError, setLoginError] = useState('');
  const [loginLoading, setLoginLoading] = useState(false);

  // Dashboard tab & state
  const [activeTab, setActiveTab] = useState('documents'); // documents | usage
  const [stats, setStats] = useState({
    total_documents: 0,
    total_chunks: 0,
    total_characters: 0,
    latest_upload_at: null,
  });
  const [documents, setDocuments] = useState([]);
  const [totalDocs, setTotalDocs] = useState(0);
  const [search, setSearch] = useState('');
  const [offset, setOffset] = useState(0);
  const [loadingDocs, setLoadingDocs] = useState(false);

  // Upload state
  const [overwrite, setOverwrite] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [dragActive, setDragActive] = useState(false);
  const fileInputRef = useRef(null);
  const replaceInputRef = useRef(null);
  const [replaceTargetTitle, setReplaceTargetTitle] = useState('');

  // Selection, rename, chunks modal, feedback
  const [selectedTitles, setSelectedTitles] = useState([]);
  const [renamingTitle, setRenamingTitle] = useState('');
  const [renameValue, setRenameValue] = useState('');
  const [inspectTitle, setInspectTitle] = useState('');
  const [notice, setNotice] = useState(null); // { type: 'success' | 'error', text: string }

  // Verify existing token on mount
  useEffect(() => {
    let cancelled = false;
    async function checkAuth() {
      if (!getStoredAdminToken()) {
        setAuthStatus('unauthenticated');
        return;
      }
      try {
        const me = await adminVerifyMe();
        if (!cancelled) {
          setAdminUser(me.username || 'admin');
          setAuthStatus('authenticated');
        }
      } catch {
        setStoredAdminToken('');
        if (!cancelled) setAuthStatus('unauthenticated');
      }
    }
    checkAuth();
    return () => {
      cancelled = true;
    };
  }, []);

  // Load stats & documents when authenticated
  useEffect(() => {
    if (authStatus === 'authenticated') {
      loadDashboardData();
    }
  }, [authStatus, search, offset]);

  function showNotice(type, text) {
    setNotice({ type, text });
  }

  async function loadDashboardData() {
    setLoadingDocs(true);
    try {
      const [statsRes, listRes] = await Promise.all([
        getAdminStats(),
        listAdminDocuments({ search, limit: PAGE_SIZE, offset }),
      ]);
      setStats(statsRes);
      setDocuments(listRes.documents || []);
      setTotalDocs(listRes.total || 0);
      setSelectedTitles([]);
    } catch (err) {
      if (err.status === 401) {
        setStoredAdminToken('');
        setAuthStatus('unauthenticated');
        return;
      }
      showNotice(
        'error',
        err instanceof TypeError
          ? `Không thể kết nối tới backend (${getApiBaseUrl()}).`
          : err.message
      );
    } finally {
      setLoadingDocs(false);
    }
  }

  async function handleLoginSubmit(e) {
    e.preventDefault();
    setLoginError('');
    setLoginLoading(true);
    try {
      const res = await adminLogin(username.trim(), password);
      setAdminUser(res.username || 'admin');
      setPassword('');
      setAuthStatus('authenticated');
    } catch (err) {
      setLoginError(
        err instanceof TypeError
          ? `Không thể kết nối tới backend (${getApiBaseUrl()}). Hãy chắc chắn FastAPI đang chạy.`
          : err.message || 'Đăng nhập thất bại'
      );
    } finally {
      setLoginLoading(false);
    }
  }

  async function handleLogout() {
    await adminLogout();
    setAdminUser('');
    setAuthStatus('unauthenticated');
    setNotice(null);
  }

  async function handleFilesUpload(fileList) {
    const files = Array.from(fileList || []);
    if (files.length === 0) return;

    setUploading(true);
    setNotice(null);
    try {
      if (files.length === 1) {
        const res = await uploadAdminDocument(files[0], { overwrite });
        showNotice(
          'success',
          `${res.replaced ? 'Đã cập nhật' : 'Đã tải lên'} "${res.filename}" (${res.chunks_created} chunks).`
        );
      } else {
        const res = await uploadAdminDocumentsBatch(files, { overwrite });
        const okCount = res.uploaded?.length || 0;
        const failCount = res.failed?.length || 0;
        if (failCount === 0) {
          showNotice(
            'success',
            `Đã tải lên thành công ${okCount} tài liệu (${res.total_chunks_created} chunks).`
          );
        } else {
          const failSummary = res.failed.map((f) => `${f.filename}: ${f.error}`).join(' | ');
          showNotice(
            okCount > 0 ? 'success' : 'error',
            `Thành công ${okCount}/${res.total_files} file. Lỗi (${failCount}): ${failSummary}`
          );
        }
      }
      setOffset(0);
      await loadDashboardData();
    } catch (err) {
      showNotice('error', err.message || 'Upload tài liệu thất bại');
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  }

  function triggerReplace(title) {
    setReplaceTargetTitle(title);
    replaceInputRef.current?.click();
  }

  async function handleReplaceFileChange(e) {
    const file = e.target.files?.[0];
    if (!file || !replaceTargetTitle) return;

    setUploading(true);
    try {
      const res = await replaceAdminDocument(replaceTargetTitle, file);
      showNotice(
        'success',
        `Đã thay thế nội dung tài liệu "${res.filename}" (${res.chunks_created} chunks mới).`
      );
      await loadDashboardData();
    } catch (err) {
      showNotice('error', err.message || 'Thay thế tài liệu thất bại');
    } finally {
      setUploading(false);
      setReplaceTargetTitle('');
      if (replaceInputRef.current) replaceInputRef.current.value = '';
    }
  }

  function startRename(title) {
    setRenamingTitle(title);
    setRenameValue(title);
  }

  async function submitRename(oldTitle) {
    const clean = renameValue.trim();
    if (!clean || clean === oldTitle) {
      setRenamingTitle('');
      return;
    }
    try {
      const res = await renameAdminDocument(oldTitle, clean);
      showNotice(
        'success',
        `Đã đổi tên "${res.old_title}" thành "${res.new_title}" (${res.chunks_updated} chunks).`
      );
      setRenamingTitle('');
      await loadDashboardData();
    } catch (err) {
      showNotice('error', err.message || 'Đổi tên thất bại');
    }
  }

  async function handleDeleteSingle(title) {
    if (!window.confirm(`Xóa vĩnh viễn tài liệu "${title}" và toàn bộ chunks?`)) return;
    try {
      const res = await deleteAdminDocument(title);
      showNotice('success', `Đã xóa "${res.title}" (${res.chunks_deleted} chunks).`);
      await loadDashboardData();
    } catch (err) {
      showNotice('error', err.message || 'Xóa tài liệu thất bại');
    }
  }

  async function handleBulkDelete() {
    if (selectedTitles.length === 0) return;
    if (
      !window.confirm(
        `Xóa vĩnh viễn ${selectedTitles.length} tài liệu đã chọn cùng toàn bộ chunks?`
      )
    ) {
      return;
    }
    try {
      const res = await bulkDeleteAdminDocuments(selectedTitles);
      showNotice(
        'success',
        `Đã xóa ${res.deleted_documents.length} tài liệu (${res.total_chunks_deleted} chunks).`
      );
      await loadDashboardData();
    } catch (err) {
      showNotice('error', err.message || 'Xóa hàng loạt thất bại');
    }
  }

  function toggleSelect(title) {
    setSelectedTitles((prev) =>
      prev.includes(title) ? prev.filter((item) => item !== title) : [...prev, title]
    );
  }

  function toggleSelectAll() {
    if (selectedTitles.length === documents.length) {
      setSelectedTitles([]);
    } else {
      setSelectedTitles(documents.map((d) => d.title));
    }
  }

  // ── Checking Auth ──
  if (authStatus === 'checking') {
    return (
      <div className="admin-login-screen">
        <div className="admin-empty">
          <Loader2 size={24} className="spin" />
          <span>Đang kiểm tra phiên đăng nhập...</span>
        </div>
      </div>
    );
  }

  // ── Login Screen ──
  if (authStatus !== 'authenticated') {
    return (
      <div className="admin-login-screen">
        <div className="admin-login-card">
          <button
            type="button"
            className="admin-back-link"
            onClick={onNavigateHome}
          >
            <ArrowLeft size={15} />
            <span>Quay lại trang Barber</span>
          </button>

          <div className="admin-login-brand">
            <span className="brand-icon">
              <Scissors size={18} />
            </span>
            <div>
              <h1>THE CROWN ADMIN</h1>
              <p>Quản trị kho tri thức Chuyên Gia Tư Vấn Tóc AI</p>
            </div>
          </div>

          <form className="admin-login-form" onSubmit={handleLoginSubmit}>
            <label className="form-field">
              <span>Tên đăng nhập</span>
              <input
                type="text"
                required
                autoComplete="username"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="admin"
              />
            </label>

            <label className="form-field">
              <span>Mật khẩu</span>
              <input
                type="password"
                required
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••"
              />
            </label>

            {loginError && <div className="admin-alert error">{loginError}</div>}

            <button
              type="submit"
              className="btn-primary btn-full"
              disabled={loginLoading}
            >
              {loginLoading ? <Loader2 size={16} className="spin" /> : <Lock size={16} />}
              <span>{loginLoading ? 'Đang đăng nhập...' : 'Đăng nhập Admin'}</span>
            </button>

            <p className="admin-login-hint">
              Tài khoản mặc định: <code>admin</code> / <code>123456</code>
            </p>
          </form>
        </div>
      </div>
    );
  }

  // ── Authenticated Admin Dashboard ──
  return (
    <div className="admin-shell">
      <header className="admin-topbar">
        <div className="container admin-topbar-inner">
          <div className="brand-mark">
            <span className="brand-icon">
              <ShieldCheck size={17} />
            </span>
            <div>
              <span className="brand-name">THE CROWN ADMIN</span>
              <span className="brand-sub">QUẢN LÝ TÀI LIỆU RAG CHATBOT</span>
            </div>
          </div>

          <div className="admin-topbar-actions">
            <button
              type="button"
              className="btn-ghost"
              onClick={onNavigateHome}
            >
              <ArrowLeft size={15} />
              <span>Về trang khách</span>
            </button>
            <span className="admin-user-pill">{adminUser}</span>
            <button
              type="button"
              className="btn-outline btn-sm"
              onClick={handleLogout}
            >
              <LogOut size={14} />
              <span>Đăng xuất</span>
            </button>
          </div>
        </div>
      </header>

      <main className="container admin-main">
        {/* Tab Switcher */}
        <div className="admin-tabs">
          <button
            type="button"
            className={`admin-tab-btn ${activeTab === 'documents' ? 'active' : ''}`}
            onClick={() => setActiveTab('documents')}
          >
            <FileText size={16} />
            <span>Quản lý tài liệu</span>
          </button>
          <button
            type="button"
            className={`admin-tab-btn ${activeTab === 'usage' ? 'active' : ''}`}
            onClick={() => setActiveTab('usage')}
          >
            <Activity size={16} />
            <span>Thống kê Token &amp; Tối ưu</span>
          </button>
        </div>

        {/* Feedback Banner */}
        {notice && (
          <div className={`admin-alert ${notice.type}`}>
            <span>{notice.text}</span>
            <button
              type="button"
              className="admin-alert-close"
              onClick={() => setNotice(null)}
              aria-label="Đóng thông báo"
            >
              <X size={15} />
            </button>
          </div>
        )}

        {activeTab === 'usage' ? (
          <AdminUsageTab onNotice={showNotice} />
        ) : (
          <>
        {/* KPI Stats */}
        <section className="admin-stats-grid">
          <div className="admin-stat-card">
            <div className="admin-stat-icon">
              <FileText size={19} />
            </div>
            <div>
              <span className="admin-stat-label">Tổng tài liệu</span>
              <strong className="admin-stat-value">{formatNumber(stats.total_documents)}</strong>
            </div>
          </div>

          <div className="admin-stat-card">
            <div className="admin-stat-icon">
              <Layers size={19} />
            </div>
            <div>
              <span className="admin-stat-label">Tổng số Chunks</span>
              <strong className="admin-stat-value">{formatNumber(stats.total_chunks)}</strong>
            </div>
          </div>

          <div className="admin-stat-card">
            <div className="admin-stat-icon">
              <Database size={19} />
            </div>
            <div>
              <span className="admin-stat-label">Tổng ký tự đã index</span>
              <strong className="admin-stat-value">{formatNumber(stats.total_characters)}</strong>
            </div>
          </div>

          <div className="admin-stat-card">
            <div className="admin-stat-icon">
              <Upload size={19} />
            </div>
            <div>
              <span className="admin-stat-label">Cập nhật gần nhất</span>
              <strong className="admin-stat-date">{formatDate(stats.latest_upload_at)}</strong>
            </div>
          </div>
        </section>

        {/* Drag & Drop Upload Area */}
        <section
          className={`admin-upload-zone ${dragActive ? 'drag-active' : ''}`}
          onDragOver={(e) => {
            e.preventDefault();
            setDragActive(true);
          }}
          onDragLeave={() => setDragActive(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragActive(false);
            handleFilesUpload(e.dataTransfer.files);
          }}
        >
          <input
            ref={fileInputRef}
            type="file"
            multiple
            accept={ACCEPTED_FILES}
            hidden
            onChange={(e) => handleFilesUpload(e.target.files)}
          />
          <input
            ref={replaceInputRef}
            type="file"
            accept={ACCEPTED_FILES}
            hidden
            onChange={handleReplaceFileChange}
          />

          <div className="admin-upload-info">
            <div className="admin-upload-icon">
              {uploading ? <Loader2 size={24} className="spin" /> : <FolderUp size={24} />}
            </div>
            <div>
              <h3>{uploading ? 'Đang trích xuất & tạo embedding...' : 'Tải lên tài liệu mới cho AI'}</h3>
              <p>
                Kéo thả 1 hoặc nhiều file vào đây, hoặc nhấn nút chọn file. Hỗ trợ:{' '}
                <strong>PDF, DOCX, XLSX, XLS, PPTX</strong>.
              </p>
            </div>
          </div>

          <div className="admin-upload-controls">
            <label className="admin-checkbox">
              <input
                type="checkbox"
                checked={overwrite}
                onChange={(e) => setOverwrite(e.target.checked)}
              />
              <span>Ghi đè nếu trùng tên</span>
            </label>
            <button
              type="button"
              className="btn-primary"
              disabled={uploading}
              onClick={() => fileInputRef.current?.click()}
            >
              <Upload size={16} />
              <span>Chọn file tải lên</span>
            </button>
          </div>
        </section>

        {/* Document List Table */}
        <section className="admin-table-card">
          <div className="admin-table-toolbar">
            <div className="admin-search-box">
              <Search size={16} />
              <input
                type="text"
                placeholder="Tìm tài liệu theo tên..."
                value={search}
                onChange={(e) => {
                  setOffset(0);
                  setSearch(e.target.value);
                }}
              />
            </div>

            <div className="admin-toolbar-right">
              {selectedTitles.length > 0 && (
                <button
                  type="button"
                  className="btn-danger btn-sm"
                  onClick={handleBulkDelete}
                >
                  <Trash2 size={14} />
                  <span>Xóa đã chọn ({selectedTitles.length})</span>
                </button>
              )}
              <button
                type="button"
                className="btn-outline btn-sm"
                onClick={loadDashboardData}
                disabled={loadingDocs}
              >
                <RefreshCw size={14} className={loadingDocs ? 'spin' : ''} />
                <span>Làm mới</span>
              </button>
            </div>
          </div>

          {loadingDocs ? (
            <div className="admin-empty">
              <Loader2 size={22} className="spin" />
              <span>Đang tải danh sách tài liệu...</span>
            </div>
          ) : documents.length === 0 ? (
            <div className="admin-empty">
              <FileText size={28} />
              <span>
                {search
                  ? `Không tìm thấy tài liệu nào khớp "${search}".`
                  : 'Chưa có tài liệu nào. Hãy tải lên file PDF/DOCX ở khung phía trên.'}
              </span>
            </div>
          ) : (
            <div className="admin-table-wrap">
              <table className="admin-table">
                <thead>
                  <tr>
                    <th className="col-check">
                      <input
                        type="checkbox"
                        checked={
                          documents.length > 0 &&
                          selectedTitles.length === documents.length
                        }
                        onChange={toggleSelectAll}
                        aria-label="Chọn tất cả"
                      />
                    </th>
                    <th>Tên tài liệu</th>
                    <th>Chunks</th>
                    <th>Ký tự</th>
                    <th>Ngày cập nhật</th>
                    <th className="col-actions">Thao tác</th>
                  </tr>
                </thead>
                <tbody>
                  {documents.map((doc) => {
                    const isRenaming = renamingTitle === doc.title;
                    return (
                      <tr key={doc.title}>
                        <td className="col-check">
                          <input
                            type="checkbox"
                            checked={selectedTitles.includes(doc.title)}
                            onChange={() => toggleSelect(doc.title)}
                            aria-label={`Chọn ${doc.title}`}
                          />
                        </td>
                        <td className="col-title">
                          {isRenaming ? (
                            <div className="inline-rename">
                              <input
                                type="text"
                                value={renameValue}
                                onChange={(e) => setRenameValue(e.target.value)}
                                onKeyDown={(e) => {
                                  if (e.key === 'Enter') submitRename(doc.title);
                                  if (e.key === 'Escape') setRenamingTitle('');
                                }}
                                autoFocus
                              />
                              <button
                                type="button"
                                className="action-btn accent"
                                onClick={() => submitRename(doc.title)}
                                title="Lưu tên mới"
                              >
                                <Check size={14} />
                              </button>
                              <button
                                type="button"
                                className="action-btn"
                                onClick={() => setRenamingTitle('')}
                                title="Hủy"
                              >
                                <X size={14} />
                              </button>
                            </div>
                          ) : (
                            <span className="doc-title-text">{doc.title}</span>
                          )}
                        </td>
                        <td>{formatNumber(doc.chunk_count)}</td>
                        <td>{formatNumber(doc.total_characters)}</td>
                        <td className="col-date">{formatDate(doc.created_at)}</td>
                        <td className="col-actions">
                          <div className="row-actions">
                            <button
                              type="button"
                              className="action-btn"
                              onClick={() => setInspectTitle(doc.title)}
                              title="Xem chunks"
                            >
                              <Eye size={15} />
                            </button>
                            <button
                              type="button"
                              className="action-btn"
                              onClick={() => triggerReplace(doc.title)}
                              title="Thay thế file mới"
                            >
                              <Upload size={15} />
                            </button>
                            <button
                              type="button"
                              className="action-btn"
                              onClick={() => startRename(doc.title)}
                              title="Đổi tên tài liệu"
                            >
                              <Pencil size={15} />
                            </button>
                            <button
                              type="button"
                              className="action-btn danger"
                              onClick={() => handleDeleteSingle(doc.title)}
                              title="Xóa tài liệu"
                            >
                              <Trash2 size={15} />
                            </button>
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}

          {totalDocs > PAGE_SIZE && (
            <div className="admin-pagination">
              <span className="pagination-info">
                Hiển thị {offset + 1}–{Math.min(offset + PAGE_SIZE, totalDocs)} /{' '}
                {totalDocs} tài liệu
              </span>
              <div className="pagination-btns">
                <button
                  type="button"
                  className="btn-outline btn-sm"
                  disabled={offset === 0}
                  onClick={() => setOffset((prev) => Math.max(0, prev - PAGE_SIZE))}
                >
                  Trang trước
                </button>
                <button
                  type="button"
                  className="btn-outline btn-sm"
                  disabled={offset + PAGE_SIZE >= totalDocs}
                  onClick={() => setOffset((prev) => prev + PAGE_SIZE)}
                >
                  Trang sau
                </button>
              </div>
            </div>
          )}
        </section>
          </>
        )}
      </main>

      {inspectTitle && (
        <ChunksModal title={inspectTitle} onClose={() => setInspectTitle('')} />
      )}
    </div>
  );
}
