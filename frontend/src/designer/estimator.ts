/** Debounced requests of which only the answer to the latest change counts. */

export interface EstimatorOptions<I, O> {
  delayMs: number;
  send: (input: I) => Promise<O>;
  onResult: (result: O) => void;
  onError: (error: unknown) => void;
}

export function createEstimator<I, O>({ delayMs, send, onResult, onError }: EstimatorOptions<I, O>) {
  // Raised by every change, so older requests know they are out of date.
  let latest = 0;
  let timer: ReturnType<typeof setTimeout> | undefined;

  function cancel(): void {
    latest += 1;
    clearTimeout(timer);
  }

  function request(input: I): void {
    cancel();
    const id = latest;
    timer = setTimeout(() => {
      send(input).then(
        (result) => {
          if (id === latest) onResult(result);
        },
        (error) => {
          if (id === latest) onError(error);
        },
      );
    }, delayMs);
  }

  return { request, cancel };
}
