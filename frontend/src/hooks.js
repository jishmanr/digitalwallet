import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api";

/** Fetch + optional polling. Keeps showing old data while refreshing. */
export function useApi(path, { params, poll = 0 } = {}) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(true);
  const key = path + JSON.stringify(params || {});
  const keyRef = useRef(key);
  keyRef.current = key;

  const load = useCallback(async () => {
    const k = key;
    try {
      const d = await api(path, { params });
      if (keyRef.current === k) {
        setData(d);
        setError(null);
      }
    } catch (e) {
      if (keyRef.current === k) setError(e.message);
    } finally {
      if (keyRef.current === k) setLoading(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);

  useEffect(() => {
    setLoading(true);
    load();
    if (!poll) return;
    const id = setInterval(() => {
      if (!document.hidden) load();
    }, poll);
    return () => clearInterval(id);
  }, [load, poll]);

  return { data, error, loading, reload: load };
}

export function useDebounced(value, ms = 300) {
  const [v, setV] = useState(value);
  useEffect(() => {
    const id = setTimeout(() => setV(value), ms);
    return () => clearTimeout(id);
  }, [value, ms]);
  return v;
}
