import { FiX } from 'react-icons/fi';
import './Modal.css';

export default function ConfirmModal({
  isOpen,
  title = 'Confirm Action',
  message,
  confirmLabel = 'Confirm',
  confirmVariant = 'danger',
  loading = false,
  onConfirm,
  onCancel,
}) {
  if (!isOpen) return null;

  return (
    <div className="ls-modal-overlay" onClick={() => !loading && onCancel()}>
      <div className="ls-modal" style={{ maxWidth: 420 }} onClick={(e) => e.stopPropagation()}>
        <div className="ls-modal-header">
          <h3>{title}</h3>
          <button className="ls-modal-close" onClick={onCancel} disabled={loading} aria-label="Close">
            <FiX />
          </button>
        </div>
        <div className="ls-modal-body">
          <p style={{ color: 'var(--gray-600)', fontSize: '0.95rem', lineHeight: 1.5 }}>{message}</p>
        </div>
        <div className="ls-modal-footer">
          <button className="btn btn-outline" onClick={onCancel} disabled={loading}>
            Cancel
          </button>
          <button
            className={`btn ${confirmVariant === 'danger' ? 'btn-danger' : 'btn-primary'}`}
            onClick={onConfirm}
            disabled={loading}
          >
            {loading ? 'Processing...' : confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}
