/**
 * Farmer Equipment Rental - API Client Service
 * Handles HTTP requests, session token management, and backend communication.
 */

const API_BASE = "";

const api = {
  // Session storage helpers -- ONE INDEPENDENT SESSION PER TAB.
  //
  // Why namespaced keys: a plain sessionStorage key is NOT always per-tab.
  // Browsers clone sessionStorage into tabs opened from a link, and embedded
  // preview panes (e.g. Antigravity/VS Code webview previews) are iframes
  // sharing ONE sessionStorage area -- with a single shared key, login/logout
  // in one tab/preview instantly changed every other one. So this tab's
  // identity is kept in window.name (per browsing context: survives reloads
  // of THIS tab/preview, different in every other tab/preview, never cloned
  // from a link click), and the token/user are stored under keys namespaced
  // by that identity: farmer_token_<tabId> / farmer_user_<tabId>. Each tab
  // only ever reads/writes its own namespace, so tabs cannot see or clear
  // each other's sessions even when the underlying storage area is shared.
  //
  // The store itself is never localStorage (shared by every tab, survives
  // restarts). Primary store is sessionStorage; if unavailable (some
  // webviews), fall back to an in-memory store in this tab's JS realm.
  _memoryStorage() {
    if (!this._memory) {
      const m = new Map();
      this._memory = {
        getItem: (k) => (m.has(k) ? m.get(k) : null),
        setItem: (k, v) => { m.set(k, String(v)); },
        removeItem: (k) => { m.delete(k); },
      };
    }
    return this._memory;
  },

  // This browsing context's persistent tab id, carried in window.name so it
  // survives reloads of this tab/preview but differs in every other one.
  _tabId() {
    if (this._tabIdValue) return this._tabIdValue;
    let id = null;
    try {
      const name = window.name || "";
      const m = name.match(/(?:^|;)farmerTab=([A-Za-z0-9_-]+)/);
      if (m) id = m[1];
      if (!id) {
        id = Date.now().toString(36) + "-" + Math.random().toString(36).slice(2, 10);
        try { window.name = ((name ? name + ";" : "") + "farmerTab=" + id).slice(0, 512); } catch (e) {}
      }
    } catch (e) {
      id = "mem-" + Date.now().toString(36) + "-" + Math.random().toString(36).slice(2, 10);
    }
    this._tabIdValue = id;
    return id;
  },

  _tokenKey() { return "farmer_token_" + this._tabId(); },
  _userKey() { return "farmer_user_" + this._tabId(); },
  _ownerKey() { return "farmer_session_owner_" + this._tabId(); },

  // This JS realm's unique id (memory only; reload/clone/duplicate = new id).
  _instanceId() {
    if (!this._instanceIdValue) {
      this._instanceIdValue = Date.now().toString(36) + "-" + Math.random().toString(36).slice(2, 10);
    }
    return this._instanceIdValue;
  },

  // Heartbeat this realm's liveness (timestamp ONLY, never session data).
  // Used to tell a duplicated/restored/cloned tab -- whose stored session
  // owner is another STILL-OPEN tab -- apart from this same tab reloading
  // (owner realm gone, heartbeat removed on pagehide). Background tabs can
  // have timers throttled to ~1/min, hence the generous freshness window.
  _startHeartbeat() {
    if (this._heartbeatStarted) return;
    this._heartbeatStarted = true;
    const key = "farmer_tab_" + this._instanceId();
    const beat = () => { try { localStorage.setItem(key, String(Date.now())); } catch (e) {} };
    beat();
    this._heartbeatTimer = setInterval(beat, 2000);
    try {
      window.addEventListener("pagehide", () => {
        try { localStorage.removeItem(key); } catch (e) {}
        if (this._heartbeatTimer) clearInterval(this._heartbeatTimer);
        this._heartbeatStarted = false;
      });
      window.addEventListener("pageshow", () => {
        if (!this._heartbeatStarted) this._startHeartbeat();
      });
    } catch (e) {}
  },

  _heartbeatFresh(id) {
    try {
      const ts = parseInt(localStorage.getItem("farmer_tab_" + id), 10);
      return !!ts && (Date.now() - ts < 75000);
    } catch (e) { return false; }
  },

  // Give this tab a brand-new identity (used when this tab turn out to be a
  // clone/duplicate of a still-open tab): from now on it reads/writes only
  // its own fresh namespace. The other tab's keys are left untouched.
  _switchTabIdentity() {
    const nid = Date.now().toString(36) + "-" + Math.random().toString(36).slice(2, 10);
    this._tabIdValue = nid;
    try {
      const name = window.name || "";
      const cleaned = name.replace(/(?:^|;)farmerTab=[A-Za-z0-9_-]+/, "").replace(/^;+/, "").replace(/;+$/, "");
      window.name = ((cleaned ? cleaned + ";" : "") + "farmerTab=" + nid).slice(0, 512);
    } catch (e) {}
    return nid;
  },

  _storage() {
    if (this._primaryStorage) return this._primaryStorage;
    let primary;
    try {
      sessionStorage.getItem(this._tokenKey());
      primary = sessionStorage;
    } catch (e) {
      primary = this._memoryStorage();
    }
    this._primaryStorage = primary;
    try { this._claimTabSession(primary); } catch (e) {}
    return primary;
  },

  _claimTabSession(primary) {
    this._startHeartbeat();
    // Sweep heartbeat keys of realms that vanished without pagehide cleanup.
    try {
      const mine = "farmer_tab_" + this._instanceId();
      for (let i = localStorage.length - 1; i >= 0; i--) {
        const k = localStorage.key(i);
        if (k && k.indexOf("farmer_tab_") === 0 && k !== mine) {
          const ts = parseInt(localStorage.getItem(k), 10);
          if (!ts || Date.now() - ts > 85000) localStorage.removeItem(k);
        }
      }
    } catch (e) {}

    // This tab only ever sees its own namespace. A cloned/duplicated/
    // restored tab may nevertheless have inherited ANOTHER tab's namespace
    // identity (window.name) together with its sessionStorage copy. The
    // session's owner realm id tells them apart:
    //  - owner still heartbeating  -> that other tab is open; this tab is a
    //    clone/duplicate -> switch to a fresh identity (start logged out).
    //  - owner gone                -> this same tab reloading/continuing ->
    //    adopt the session under the new realm id.
    // Other tabs' keys are never deleted here: in a shared storage area
    // they are the other tab's live session.
    const myInstance = this._instanceId();
    const owner = primary.getItem(this._ownerKey());
    const hasSession = !!(primary.getItem(this._tokenKey()) || primary.getItem(this._userKey()));
    if (!owner && !hasSession) {
      primary.setItem(this._ownerKey(), myInstance);
    } else if (!owner) {
      // Session stored by the previous build (no owner recorded): keep it
      // only for a genuine reload/back-forward of this tab.
      let navType = null;
      try {
        const entries = performance.getEntriesByType && performance.getEntriesByType("navigation");
        if (entries && entries.length) navType = entries[0].type;
      } catch (e) {}
      if (navType === "reload" || navType === "back_forward") {
        primary.setItem(this._ownerKey(), myInstance);
      } else {
        this._switchTabIdentity();
        primary.setItem(this._ownerKey(), myInstance);
      }
    } else if (owner !== myInstance) {
      if (this._heartbeatFresh(owner)) {
        this._switchTabIdentity();
        primary.setItem(this._ownerKey(), myInstance);
      } else {
        primary.setItem(this._ownerKey(), myInstance);
      }
    }

    const tk = this._tokenKey();
    const uk = this._userKey();
    // An orphan user without a token is not a session either -- drop it so
    // getUser() cannot report a logged-out user.
    if (!primary.getItem(tk) && primary.getItem(uk)) {
      primary.removeItem(tk);
      primary.removeItem(uk);
    }
    // Legacy non-namespaced keys from older builds are never read again;
    // remove them from this storage view so no stale login can resurrect.
    primary.removeItem("farmer_token");
    primary.removeItem("farmer_user");
    primary.removeItem("farmer_session_owner");
    try {
      localStorage.removeItem("farmer_token");
      localStorage.removeItem("farmer_user");
    } catch (e) {}
  },

  getToken() {
    try { return this._storage().getItem(this._tokenKey()); } catch (e) { return null; }
  },

  getUser() {
    try {
      const u = this._storage().getItem(this._userKey());
      return u ? JSON.parse(u) : null;
    } catch (e) {
      return null;
    }
  },

  setSession(token, user) {
    try {
      const s = this._storage();
      if (token) s.setItem(this._tokenKey(), token);
      if (user) s.setItem(this._userKey(), JSON.stringify(user));
      s.setItem(this._ownerKey(), this._instanceId());
    } catch (e) {
      // Primary store became unavailable mid-session: switch THIS TAB to the
      // in-memory store. Never fall back to localStorage -- that would share
      // this tab's session with every other tab.
      const s = this._memoryStorage();
      this._primaryStorage = s;
      if (token) s.setItem(this._tokenKey(), token);
      if (user) s.setItem(this._userKey(), JSON.stringify(user));
      s.setItem(this._ownerKey(), this._instanceId());
    }
    try {
      // remove legacy persisted session to prevent "refresh logs into another account" confusion
      localStorage.removeItem("farmer_token");
      localStorage.removeItem("farmer_user");
    } catch (e) {}
  },

  // Cache the user in the SAME store as the token (previously getMe() and
  // updateProfile() wrote farmer_user to localStorage while the token lived in
  // sessionStorage, so profile updates never showed and a new tab inherited an
  // orphan user with no token).
  setUser(user) {
    if (!user) return;
    try {
      this._storage().setItem(this._userKey(), JSON.stringify(user));
    } catch (e) {
      const s = this._memoryStorage();
      this._primaryStorage = s;
      s.setItem(this._userKey(), JSON.stringify(user));
    }
  },

  clearSession() {
    // Clear ONLY this tab's namespaced session (sessionStorage or the
    // in-memory fallback) plus legacy leftovers. In a shared storage area
    // (Antigravity previews) other tabs' namespaces stay intact, so logging
    // out here does not log out any other tab.
    try {
      const s = this._storage();
      s.removeItem(this._tokenKey());
      s.removeItem(this._userKey());
      s.removeItem(this._ownerKey());
    } catch (e) {}
    try {
      sessionStorage.removeItem(this._tokenKey());
      sessionStorage.removeItem(this._userKey());
      sessionStorage.removeItem(this._ownerKey());
      sessionStorage.removeItem("farmer_token");
      sessionStorage.removeItem("farmer_user");
      sessionStorage.removeItem("farmer_session_owner");
    } catch (e) {}
    try { localStorage.removeItem("farmer_token"); } catch (e) {}
    try { localStorage.removeItem("farmer_user"); } catch (e) {}
  },

  isAuthenticated() {
    return !!this.getToken();
  },

  // Base HTTP Request Wrapper
  async request(endpoint, options = {}) {
    const url = `${API_BASE}${endpoint}`;
    const headers = {
      "Content-Type": "application/json",
      ...(options.headers || {})
    };

    const token = this.getToken();
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }

    try {
      const response = await fetch(url, {
        ...options,
        headers
      });

      const data = await response.json().catch(() => ({}));

      if (!response.ok) {
        // Extract meaningful error detail
        let message = "An unexpected error occurred.";
        if (data && data.detail) {
          if (Array.isArray(data.detail)) {
            message = data.detail.map(d => d.msg || d.message || JSON.stringify(d)).join(", ");
          } else if (typeof data.detail === "string") {
            message = data.detail;
          }
        }

        if (response.status === 401) {
          message = message === "An unexpected error occurred."
            ? "Session expired or authentication failed. Please sign in."
            : message;
          // A 401 from login/register means bad credentials for that attempt --
          // it is NOT an expired existing session, so never destroy a valid
          // session (e.g. user A) because a sign-in attempt for user B failed.
          const isCredentialAttempt =
            endpoint.startsWith("/api/auth/login") || endpoint.startsWith("/api/auth/register");
          if (!isCredentialAttempt) {
            const hadSession = !!token;
            this.clearSession();
            // Notify the app so it can refresh UI and prompt re-login (prevents "refresh logs out to other account" confusion)
            if (hadSession && typeof window !== "undefined" && window.app && typeof window.app.handleAuthExpired === "function") {
              window.app.handleAuthExpired(message, { promptLogin: true });
            }
          }
        } else if (response.status === 403) {
          if (message === "An unexpected error occurred.") message = "You do not have permission to perform this action.";
        } else if (response.status === 409) {
          if (message === "An unexpected error occurred.") message = "Conflicting booking exists for this equipment.";
        }

        const err = new Error(message);
        err.status = response.status;
        err.data = data;
        throw err;
      }

      return data;
    } catch (error) {
      throw error;
    }
  },

  // Auth API
  async register(payload) {
    const res = await this.request("/api/auth/register", {
      method: "POST",
      body: JSON.stringify(payload)
    });
    this.setSession(res.access_token, res.user);
    return res;
  },

  async login(phone_number, password) {
    const res = await this.request("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ phone_number, password })
    });
    this.setSession(res.access_token, res.user);
    return res;
  },

  async getMe() {
    const user = await this.request("/api/auth/me");
    this.setUser(user);
    return user;
  },

  async updateProfile(payload) {
    const user = await this.request("/api/auth/profile", {
      method: "PUT",
      body: JSON.stringify(payload)
    });
    this.setUser(user);
    return user;
  },

  // Equipment API
  async getEquipment(filters = {}) {
    const params = new URLSearchParams();
    if (filters.category && filters.category !== "all") params.append("category", filters.category);
    if (filters.village) params.append("village", filters.village);
    if (filters.district) params.append("district", filters.district);
    if (filters.max_price) params.append("max_price", filters.max_price);
    if (filters.search) params.append("search", filters.search);

    const qs = params.toString() ? `?${params.toString()}` : "";
    return await this.request(`/api/equipment${qs}`);
  },

  async getMyListings() {
    return await this.request("/api/equipment/my-listings");
  },

  async getEquipmentById(id) {
    return await this.request(`/api/equipment/${id}`);
  },

  // Upload a listing photo (multipart). Returns { url } to pass as image_url.
  // No Content-Type header is set here -- the browser adds the multipart
  // boundary automatically for FormData bodies.
  async uploadImage(file) {
    const formData = new FormData();
    formData.append("file", file);
    const headers = {};
    const token = this.getToken();
    if (token) headers["Authorization"] = `Bearer ${token}`;

    const response = await fetch("/api/equipment/upload-image", {
      method: "POST",
      headers,
      body: formData
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      const message = (data && typeof data.detail === "string")
        ? data.detail
        : "Image upload failed. Please try a smaller JPG/PNG photo.";
      const err = new Error(message);
      err.status = response.status;
      err.data = data;
      if (response.status === 401) {
        this.clearSession();
        if (typeof window !== "undefined" && window.app && typeof window.app.handleAuthExpired === "function") {
          window.app.handleAuthExpired(message, { promptLogin: true });
        }
      }
      throw err;
    }
    return data;
  },

  async createEquipment(payload) {
    return await this.request("/api/equipment", {
      method: "POST",
      body: JSON.stringify(payload)
    });
  },

  async updateEquipment(id, payload) {
    return await this.request(`/api/equipment/${id}`, {
      method: "PUT",
      body: JSON.stringify(payload)
    });
  },

  async deleteEquipment(id) {
    return await this.request(`/api/equipment/${id}`, {
      method: "DELETE"
    });
  },

  // Rentals API
  async createRentalRequest(payload) {
    return await this.request("/api/rentals", {
      method: "POST",
      body: JSON.stringify(payload)
    });
  },

  async getMyRequests() {
    return await this.request("/api/rentals/my-requests");
  },

  async getRequestsReceived() {
    return await this.request("/api/rentals/requests-received");
  },

  async getMyBookings() {
    return await this.request("/api/rentals/my-bookings");
  },

  async acceptRequest(id) {
    return await this.request(`/api/rentals/${id}/accept`, {
      method: "PATCH"
    });
  },

  async rejectRequest(id) {
    return await this.request(`/api/rentals/${id}/reject`, {
      method: "PATCH"
    });
  },

  async cancelRequest(id) {
    return await this.request(`/api/rentals/${id}/cancel`, {
      method: "PATCH"
    });
  },

  async completeBooking(id) {
    return await this.request(`/api/rentals/${id}/complete`, {
      method: "PATCH"
    });
  },

  async getRentalById(id) {
    return await this.request(`/api/rentals/${id}`);
  }
};
