import { useEffect, useState } from "preact/hooks";

import { Designer } from "./ui/Designer";

export function App() {
  const [status, setStatus] = useState("載入中");
  const [started, setStarted] = useState(false);

  useEffect(() => {
    fetch("/api/health")
      .then((response) => response.json())
      .then((body: { status: string }) => setStatus(body.status));
    // The designer starts after the health check has been sent.
    setStarted(true);
  }, []);

  return (
    <main>
      <h1>F1 非正常賽車設計模擬遊戲</h1>
      <p role="status">後端狀態：{status}</p>
      {started && <Designer />}
    </main>
  );
}
