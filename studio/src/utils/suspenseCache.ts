type CacheEntry<T> =
  | { status: 'pending'; promise: Promise<T> }
  | { status: 'resolved'; value: T }
  | { status: 'rejected'; error: unknown };

const resourceMap = new Map<string, CacheEntry<unknown>>();

/**
 * Suspense-compatible resource reader so @remotion/three's <SuspenseLoader>
 * holds frame capture until all async SVGs, GLBs, VRMs, and Rapier pre-bakes resolve.
 */
export function useSuspenseResource<T>(key: string, loader: () => Promise<T>): T {
  let entry = resourceMap.get(key) as CacheEntry<T> | undefined;
  if (!entry) {
    const promise = loader()
      .then((value) => {
        resourceMap.set(key, { status: 'resolved', value });
        return value;
      })
      .catch((error) => {
        resourceMap.set(key, { status: 'rejected', error });
        throw error;
      });
    entry = { status: 'pending', promise };
    resourceMap.set(key, entry);
  }

  if (entry.status === 'pending') {
    throw entry.promise;
  }
  if (entry.status === 'rejected') {
    throw entry.error;
  }
  return entry.value;
}
