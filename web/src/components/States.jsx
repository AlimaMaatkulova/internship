import { RefreshCw, TriangleAlert } from 'lucide-react';

export function LoadingState() {
  return (
    <div className="state" role="status">
      <span className="spinner" aria-hidden="true" />
      <p>Загружаем карту города</p>
    </div>
  );
}

export function ErrorState({ onRetry }) {
  return (
    <div className="state" role="alert">
      <span className="state-icon"><TriangleAlert size={22} aria-hidden="true" /></span>
      <p>Не удалось загрузить данные</p>
      <button type="button" className="primary" onClick={onRetry}>
        <RefreshCw size={16} aria-hidden="true" />
        Повторить
      </button>
    </div>
  );
}
