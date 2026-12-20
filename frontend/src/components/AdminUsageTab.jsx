import { useEffect, useState } from 'react';
import {
  Activity,
  Coins,
  Cpu,
  Loader2,
  RefreshCw,
  Sliders,
  Sparkles,
  Trash2,
  Zap,
} from 'lucide-react';
import { getAdminUsage, resetAdminUsage } from '../api/adminApi';

const OPERATION_LABELS = {
  chat: 'Chat (Stateless)',
  chat_session: 'Chat Session (Tư vấn)',
  embedding_query: 'Embedding Câu hỏi',
  embedding_document: 'Embedding Tài liệu',
};

function formatNumber(n) {
  return new Intl.NumberFormat('vi-VN').format(Number(n || 0));
}

function formatDate(value) {
  if (!value) return '—';
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return String(value);
  return d.toLocaleString('vi-VN', {
    day: '2-digit',
    month: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });
}

export default function AdminUsageTab({ onNotice }) {
  const [days, setDays] = useState(30);
  const [usage, setUsage] = useState(null);
  const [loading, setLoading] = useState(true);
  const [resetting, setResetting] = useState(false);

  async function loadUsage(selectedDays = days) {
    setLoading(true);
    try {
      const res = await getAdminUsage({ days: selectedDays, recentLimit: 25 });
      setUsage(res);
    } catch (err) {
      onNotice?.('error', err.message || 'Không tải được thống kê token');
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadUsage(days);
  }, [days]);

  async function handleReset() {
    if (!window.confirm('Xóa toàn bộ lịch sử thống kê token hiện tại?')) return;
    setResetting(true);
    try {
      const res = await resetAdminUsage();
      onNotice?.('success', `Đã xóa ${formatNumber(res.records_deleted)} bản ghi thống kê token.`);
      await loadUsage(days);
    } catch (err) {
      onNotice?.('error', err.message || 'Không thể xóa lịch sử thống kê');
    } finally {
      setResetting(false);
    }
  }

  if (loading && !usage) {
    return (
      <div className="admin-empty">
        <Loader2 size={24} className="spin" />
        <span>Đang tải thống kê token...</span>
      </div>
    );
  }

  const summary = usage?.summary || {
    total_requests: 0,
    total_prompt_tokens: 0,
    total_completion_tokens: 0,
    total_tokens: 0,
    total_tokens_saved: 0,
    cache_hits: 0,
    estimated_cost_usd: 0,
  };
  const cfg = usage?.optimization_config;

  return (
    <div className="usage-tab-root">
      {/* Toolbar */}
      <div className="usage-toolbar">
        <div className="usage-range-group">
          {[7, 30, 90].map((d) => (
            <button
              key={d}
              type="button"
              className={`usage-range-btn ${days === d ? 'active' : ''}`}
              onClick={() => setDays(d)}
            >
              {d} ngày
            </button>
          ))}
        </div>

        <div className="admin-toolbar-right">
          <button
            type="button"
            className="btn-outline btn-sm"
            onClick={() => loadUsage(days)}
            disabled={loading}
          >
            <RefreshCw size={14} className={loading ? 'spin' : ''} />
            <span>Làm mới</span>
          </button>
          <button
            type="button"
            className="btn-danger btn-sm"
            onClick={handleReset}
            disabled={resetting}
          >
            <Trash2 size={14} />
            <span>Reset thống kê</span>
          </button>
        </div>
      </div>

      {/* KPI Cards */}
      <section className="admin-stats-grid">
        <div className="admin-stat-card">
          <div className="admin-stat-icon">
            <Activity size={19} />
          </div>
          <div>
            <span className="admin-stat-label">Tổng Token đã dùng ({days} ngày)</span>
            <strong className="admin-stat-value">{formatNumber(summary.total_tokens)}</strong>
            <span className="usage-sub-metric">
              {formatNumber(summary.total_requests)} lượt gọi API
            </span>
          </div>
        </div>

        <div className="admin-stat-card">
          <div className="admin-stat-icon">
            <Cpu size={19} />
          </div>
          <div>
            <span className="admin-stat-label">Input / Output Token</span>
            <strong className="admin-stat-value">
              {formatNumber(summary.total_prompt_tokens)}
            </strong>
            <span className="usage-sub-metric">
              Output: {formatNumber(summary.total_completion_tokens)} tokens
            </span>
          </div>
        </div>

        <div className="admin-stat-card">
          <div className="admin-stat-icon">
            <Sparkles size={19} />
          </div>
          <div>
            <span className="admin-stat-label">Token đã tiết kiệm</span>
            <strong className="admin-stat-value usage-saved-value">
              {formatNumber(summary.total_tokens_saved)}
            </strong>
            <span className="usage-sub-metric">
              {formatNumber(summary.cache_hits)} lần trúng Cache Embedding
            </span>
          </div>
        </div>

        <div className="admin-stat-card">
          <div className="admin-stat-icon">
            <Coins size={19} />
          </div>
          <div>
            <span className="admin-stat-label">Chi phí ước tính (USD)</span>
            <strong className="admin-stat-value">
              ${Number(summary.estimated_cost_usd || 0).toFixed(4)}
            </strong>
            <span className="usage-sub-metric">Cấu hình đơn giá trong .env</span>
          </div>
        </div>
      </section>

      {/* Active Optimization Config */}
      {cfg && (
        <section className="admin-table-card usage-config-card">
          <div className="usage-card-header">
            <Sliders size={16} />
            <h3>Cấu hình Tối ưu Token &amp; Context đang bật</h3>
          </div>
          <div className="usage-config-grid">
            <div className="usage-config-item">
              <span>Giới hạn Context RAG</span>
              <strong>{formatNumber(cfg.max_context_tokens)} tokens</strong>
            </div>
            <div className="usage-config-item">
              <span>Số chunk truy xuất (TOP_K)</span>
              <strong>{cfg.top_k} chunks</strong>
            </div>
            <div className="usage-config-item">
              <span>Lọc chunk nhiễu (Sim Drop)</span>
              <strong>≤ {cfg.context_max_similarity_drop}</strong>
            </div>
            <div className="usage-config-item">
              <span>Lịch sử hội thoại giữ lại</span>
              <strong>
                {cfg.max_history_messages} tin (≤ {cfg.max_history_msg_chars} ký tự/tin)
              </strong>
            </div>
            <div className="usage-config-item">
              <span>Giới hạn Output mỗi lượt</span>
              <strong>
                {cfg.max_output_tokens > 0
                  ? `${formatNumber(cfg.max_output_tokens)} tokens`
                  : 'Không giới hạn (tự động)'}
              </strong>
            </div>
            <div className="usage-config-item">
              <span>Cache Embedding câu hỏi</span>
              <strong>{formatNumber(cfg.query_embedding_cache_size)} câu gần nhất</strong>
            </div>
          </div>
        </section>
      )}

      {/* Breakdown by Operation */}
      <section className="admin-table-card">
        <div className="usage-card-header">
          <Zap size={16} />
          <h3>Phân bổ Token theo loại tác vụ</h3>
        </div>
        {!usage?.by_operation?.length ? (
          <div className="admin-empty">Chưa có dữ liệu gọi LLM / Embedding trong khoảng thời gian này.</div>
        ) : (
          <div className="admin-table-wrap">
            <table className="admin-table">
              <thead>
                <tr>
                  <th>Tác vụ</th>
                  <th>Số lượt</th>
                  <th>Prompt Tokens</th>
                  <th>Completion Tokens</th>
                  <th>Tổng Tokens</th>
                  <th>Tiết kiệm</th>
                  <th>Chi phí ($)</th>
                </tr>
              </thead>
              <tbody>
                {usage.by_operation.map((row) => (
                  <tr key={row.operation}>
                    <td className="col-title">
                      {OPERATION_LABELS[row.operation] || row.operation}
                    </td>
                    <td>{formatNumber(row.requests)}</td>
                    <td>{formatNumber(row.prompt_tokens)}</td>
                    <td>{formatNumber(row.completion_tokens)}</td>
                    <td>
                      <strong>{formatNumber(row.total_tokens)}</strong>
                    </td>
                    <td className="usage-saved-cell">{formatNumber(row.tokens_saved)}</td>
                    <td>${Number(row.estimated_cost_usd || 0).toFixed(5)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Recent Logs */}
      <section className="admin-table-card">
        <div className="usage-card-header">
          <Activity size={16} />
          <h3>Lịch sử sử dụng gần đây</h3>
        </div>
        {!usage?.recent?.length ? (
          <div className="admin-empty">Chưa có lịch sử request nào.</div>
        ) : (
          <div className="admin-table-wrap">
            <table className="admin-table">
              <thead>
                <tr>
                  <th>Thời gian</th>
                  <th>Tác vụ</th>
                  <th>Model</th>
                  <th>Input / Output</th>
                  <th>Tổng</th>
                  <th>Context / Cache</th>
                </tr>
              </thead>
              <tbody>
                {usage.recent.map((item) => (
                  <tr key={item.id}>
                    <td className="col-date">{formatDate(item.created_at)}</td>
                    <td>{OPERATION_LABELS[item.operation] || item.operation}</td>
                    <td className="usage-model-cell">{item.model}</td>
                    <td>
                      {formatNumber(item.prompt_tokens)} / {formatNumber(item.completion_tokens)}
                    </td>
                    <td>
                      <strong>{formatNumber(item.total_tokens)}</strong>
                    </td>
                    <td>
                      {item.cached ? (
                        <span className="usage-badge cache">Cache Hit (-{item.context_tokens_saved})</span>
                      ) : item.context_chunks_used > 0 ? (
                        <span className="usage-badge">
                          {item.context_chunks_used} chunks
                          {item.context_chunks_dropped > 0
                            ? ` · lọc ${item.context_chunks_dropped}`
                            : ''}
                          {item.context_tokens_saved > 0
                            ? ` · -${formatNumber(item.context_tokens_saved)} tok`
                            : ''}
                        </span>
                      ) : (
                        '—'
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
