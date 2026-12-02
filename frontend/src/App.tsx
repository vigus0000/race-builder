import { useEffect, useState } from "preact/hooks";

export function App() {
  const [status, setStatus] = useState("載入中");

  useEffect(() => {
    fetch("/api/health")
      .then((response) => response.json())
      .then((body: { status: string }) => setStatus(body.status));
  }, []);

  return (
    <main>
      <h1>F1 非正常賽車設計模擬遊戲</h1>
      <p role="status">後端狀態：{status}</p>
    </main>
  );
}
