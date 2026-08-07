import { useCallback, useEffect, useState } from 'react';
import client from '../api/client';

export function useGeoLayers(type) {
  const [layers, setLayers] = useState([]);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(() => {
    setLoading(true);
    return client.get('/api/geo-layers', { params: type ? { type } : undefined })
      .then(res => setLayers(res.data || []))
      .catch(() => setLayers([]))
      .finally(() => setLoading(false));
  }, [type]);

  useEffect(() => { refresh(); }, [refresh]);

  return { layers, loading, refresh };
}
