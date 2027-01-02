/* Prometheus (STUDIO-01) Lightweight Pub/Sub Event Bus & Shared State Sync */
(function () {
  'use strict';

  const listeners = new Map();
  const onceWrappers = new Map();
  const store = new Map();

  function getSet(eventName) {
    let set = listeners.get(eventName);
    if (!set) {
      set = new Set();
      listeners.set(eventName, set);
    }
    return set;
  }

  function on(eventName, handler) {
    if (!eventName || typeof handler !== 'function') {
      return function noop() {};
    }
    const set = getSet(String(eventName));
    set.add(handler);
    return function unsubscribe() {
      off(eventName, handler);
    };
  }

  function once(eventName, handler) {
    if (!eventName || typeof handler !== 'function') {
      return function noop() {};
    }
    const key = String(eventName);
    const wrapped = function (payload) {
      off(key, wrapped);
      onceWrappers.delete(handler);
      handler(payload);
    };
    onceWrappers.set(handler, wrapped);
    return on(key, wrapped);
  }

  function off(eventName, handler) {
    const key = String(eventName);
    const set = listeners.get(key);
    if (!set) return;
    set.delete(handler);
    const wrapped = onceWrappers.get(handler);
    if (wrapped) {
      set.delete(wrapped);
      onceWrappers.delete(handler);
    }
    if (set.size === 0) listeners.delete(key);
  }

  function emit(eventName, payload) {
    const key = String(eventName);
    const set = listeners.get(key);
    if (!set || set.size === 0) return 0;
    const snapshot = Array.from(set);
    let called = 0;
    for (let i = 0; i < snapshot.length; i++) {
      try {
        snapshot[i](payload);
        called += 1;
      } catch (err) {
        console.error(`[StudioBus] listener error on "${key}":`, err);
      }
    }
    return called;
  }

  function setState(key, value) {
    const k = String(key);
    const prev = store.get(k);
    if (Object.is(prev, value)) return false;
    store.set(k, value);
    emit(`state:${k}`, { key: k, value, prev });
    return true;
  }

  function getState(key, fallback) {
    const k = String(key);
    return store.has(k) ? store.get(k) : fallback;
  }

  function listenerCount(eventName) {
    const set = listeners.get(String(eventName));
    return set ? set.size : 0;
  }

  function events() {
    return Array.from(listeners.keys());
  }

  window.StudioBus = {
    on,
    once,
    off,
    emit,
    setState,
    getState,
    listenerCount,
    events,
  };
})();
