export function ErrorState(props: { error: string; onRetry?: () => void }) {
  return (
    <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
      <div className="font-semibold">请求失败</div>
      <div className="mt-1 whitespace-pre-wrap">{props.error}</div>
      {props.onRetry && (
        <button
          className="mt-3 rounded-md bg-red-600 px-3 py-1.5 text-white hover:bg-red-700"
          onClick={props.onRetry}
        >
          重试
        </button>
      )}
    </div>
  );
}
