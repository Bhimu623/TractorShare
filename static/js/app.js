/**
 * Farmer Equipment Rental - Main Application Controller
 * Handles SPA navigation, UI rendering, event handling, and data binding.
 */

const CATEGORY_IMAGES = {
  "Tractor": "https://images.unsplash.com/photo-1592982537447-7440770cbfc9?auto=format&fit=crop&w=800&q=80",
  "Rotavator": "https://images.unsplash.com/photo-1627920769842-6887c6df05ca?auto=format&fit=crop&w=800&q=80",
  "Harvester": "https://images.unsplash.com/photo-1500937386664-56d1dfef3854?auto=format&fit=crop&w=800&q=80",
  "Power Weeder": "https://images.unsplash.com/photo-1595974482597-4b8da8879bc5?auto=format&fit=crop&w=800&q=80",
  "Sprayer": "https://images.unsplash.com/photo-1595838796799-633ff8d1e43e?auto=format&fit=crop&w=800&q=80",
  "Seed Drill": "https://images.unsplash.com/photo-1589923188900-85dae523342b?auto=format&fit=crop&w=800&q=80",
  "Thresher": "https://images.unsplash.com/photo-1574943320219-553eb213f72d?auto=format&fit=crop&w=800&q=80",
  "Other": "https://images.unsplash.com/photo-1592982537447-7440770cbfc9?auto=format&fit=crop&w=800&q=80"
};

const app = {
  currentView: "home",
  activeEquipmentDetail: null,

  // Initialize Application
  async init() {
    // Visible build stamp: if this does not say build 20261211_08, the tab is
    // still running cached old code -- hard-refresh with Ctrl+Shift+R.
    const stamp = document.getElementById("buildStamp");
    if (stamp) stamp.textContent = "build 20261211_08 · session: this tab only";
    i18n.updateDOM();
    this.checkAuthState();
    this.setupDatePickers();

    // The "storage" event only fires for localStorage changes in OTHER tabs.
    // Sessions are per-tab (sessionStorage, or in-memory fallback -- see
    // api.js; localStorage is never used for auth), so tabs do not
    // share/log each other out. This only matters for legacy localStorage
    // cleanup done by another tab, and simply re-checks this tab's own state.
    window.addEventListener("storage", (e) => {
      if (e.key === "farmer_token" || e.key === "farmer_user") {
        // Refresh this tab's auth UI from its own session store.
        api.getToken();
        this.checkAuthState();
        if (!api.isAuthenticated() && (this.currentView === "dashboard" || this.currentView === "list")) {
          this.navigate("home");
        }
      }
    });

    // If a session token exists, validate it so stale/invalid tokens don't cause confusing "logout" on refresh.
    if (api.isAuthenticated()) {
      try {
        await api.getMe();
        this.checkAuthState();
      } catch (err) {
        // api.request() clears session and triggers handleAuthExpired() on 401.
        // If something else failed (e.g. server down), keep the local session and let the user retry.
        if (err && err.status !== 401) {
          console.warn('Session validation failed:', err);
        }
      }
    }

    // Handle hash navigation (recompute after potential auth-expiry handling)
    let hash = window.location.hash.replace("#", "") || "home";
    if (!api.isAuthenticated() && (hash === "dashboard" || hash === "list")) {
      hash = "home";
    }
    this.navigate(hash);

    // Initial load
    this.loadFeaturedEquipment();
  },

  setupDatePickers() {
    // Set min datetime on rental start to now
    const now = new Date();
    const isoNow = new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
    const startInput = document.getElementById("reqStartDate");
    const endInput = document.getElementById("reqEndDate");
    if (startInput) startInput.min = isoNow;
    if (endInput) endInput.min = isoNow;
  },

  // View Navigation
  navigate(viewName, tabName = null) {
    const protectedViews = ["dashboard", "list"];
    if (protectedViews.includes(viewName) && !api.isAuthenticated()) {
      this.showToast("Please sign in or register to access this feature.", "info");
      this.openAuthModal("login");
      // Keep the user on a public view
      if (this.currentView === "dashboard" || this.currentView === "list") {
        viewName = "home";
      } else {
        return;
      }
    }

    this.currentView = viewName;
    window.location.hash = viewName;

    // Toggle view elements
    document.querySelectorAll(".view").forEach(v => v.classList.remove("active"));
    const target = document.getElementById(`view-${viewName}`);
    if (target) target.classList.add("active");

    // Update bottom nav
    document.querySelectorAll(".bottom-nav-item").forEach(b => b.classList.remove("active"));
    const bnav = document.getElementById(`bnav-${viewName}`);
    if (bnav) bnav.classList.add("active");

    // Update desktop nav
    document.querySelectorAll(".desktop-nav a").forEach(a => a.classList.remove("active"));
    const dnav = document.getElementById(`nav-${viewName}`);
    if (dnav) dnav.classList.add("active");

    // Route-specific data loading
    if (viewName === "home") {
      this.loadFeaturedEquipment();
    } else if (viewName === "find") {
      this.applyFindFilters();
    } else if (viewName === "dashboard") {
      this.loadDashboard();
      if (tabName) this.switchDashTab(tabName);
    } else if (viewName === "list") {
      // Pre-fill village and district if user is authenticated
      const user = api.getUser();
      if (user) {
        document.getElementById("newEqVillage").value = user.village || "";
        document.getElementById("newEqDistrict").value = user.district || "";
      }
    }

    window.scrollTo({ top: 0, behavior: "smooth" });
  },

  // Authentication State & UI
  checkAuthState() {
    const authActions = document.getElementById("authActions");
    const navDash = document.getElementById("nav-dash");
    const user = api.getUser();

    if (api.isAuthenticated() && user) {
      if (navDash) navDash.style.display = "inline-block";
      authActions.innerHTML = `
        <div class="user-pill" onclick="app.navigate('dashboard', 'profile')" title="View profile">
          <span>👤</span>
          <span>${this.escapeHtml(user.full_name.split(" ")[0])} (${this.escapeHtml(user.village)})</span>
        </div>
        <button class="btn btn-secondary btn-sm" onclick="app.handleLogout()" style="margin-left:0.35rem;" data-i18n="logoutBtn">
          ${i18n.t("logoutBtn")}
        </button>
      `;
    } else {
      if (navDash) navDash.style.display = "none";
      authActions.innerHTML = `
        <button class="btn btn-secondary btn-sm" onclick="app.openAuthModal('login')" data-i18n="loginBtn">${i18n.t("loginBtn")}</button>
        <button class="btn btn-primary btn-sm" onclick="app.openAuthModal('register')" data-i18n="registerBtn">${i18n.t("registerBtn")}</button>
      `;
    }
  },

  openAuthModal(mode = "login") {
    this.switchAuthMode(mode);
    const modal = document.getElementById("authModal");
    if (modal) modal.classList.add("active");
  },

  switchAuthMode(mode) {
    const tabLogin = document.getElementById("authTabLogin");
    const tabRegister = document.getElementById("authTabRegister");
    const formLogin = document.getElementById("loginForm");
    const formRegister = document.getElementById("registerForm");
    const title = document.getElementById("authModalTitle");

    if (mode === "login") {
      tabLogin.style.fontWeight = "700";
      tabLogin.style.borderBottom = "2px solid var(--primary-700)";
      tabLogin.style.color = "var(--primary-800)";
      tabRegister.style.fontWeight = "500";
      tabRegister.style.borderBottom = "none";
      tabRegister.style.color = "var(--neutral-600)";
      formLogin.style.display = "block";
      formRegister.style.display = "none";
      title.textContent = "Sign In";
    } else {
      tabRegister.style.fontWeight = "700";
      tabRegister.style.borderBottom = "2px solid var(--primary-700)";
      tabRegister.style.color = "var(--primary-800)";
      tabLogin.style.fontWeight = "500";
      tabLogin.style.borderBottom = "none";
      tabLogin.style.color = "var(--neutral-600)";
      formRegister.style.display = "block";
      formLogin.style.display = "none";
      title.textContent = "Register Farmer Account";
    }
  },

  async handleLogin(event) {
    if (event) event.preventDefault();
    const phoneInput = document.getElementById("loginPhone");
    const passInput = document.getElementById("loginPassword");
    const errBox = document.getElementById("loginError");
    if (errBox) errBox.style.display = "none";

    const phone = phoneInput ? phoneInput.value.trim() : "";
    const password = passInput ? passInput.value : "";

    if (!phone || !password) {
      if (errBox) {
        errBox.textContent = "Please enter both mobile number and password.";
        errBox.style.display = "block";
      }
      this.showToast("Please enter both mobile number and password.", "error");
      return;
    }

    const btnSubmit = document.getElementById("btnLoginSubmit") || document.querySelector("#loginForm button[type='submit']");
    const originalText = btnSubmit ? btnSubmit.textContent : "Sign In";
    if (btnSubmit) {
      btnSubmit.disabled = true;
      btnSubmit.textContent = "Signing In...";
    }

    try {
      const res = await api.login(phone, password);
      this.closeModal("authModal");
      this.checkAuthState();
      this.showToast(`Welcome back, ${res.user.full_name}!`, "success");

      // If equipment detail modal is open, refresh it with new user's context
      const detailModal = document.getElementById("detailModal");
      if (this.activeEquipmentDetail && detailModal && detailModal.classList.contains("active")) {
        await this.openEquipmentDetail(this.activeEquipmentDetail.id);
      } else if (this.currentView === "home") {
        this.navigate("dashboard");
      } else {
        this.navigate(this.currentView);
      }
    } catch (err) {
      if (errBox) {
        errBox.textContent = err.message || "Invalid mobile number or password.";
        errBox.style.display = "block";
      }
      this.showToast(err.message || "Invalid mobile number or password.", "error");
    } finally {
      if (btnSubmit) {
        btnSubmit.disabled = false;
        btnSubmit.textContent = originalText;
      }
    }
  },

  async handleRegister(event) {
    event.preventDefault();
    const full_name = document.getElementById("regName").value.trim();
    const phone_number = document.getElementById("regPhone").value.trim();
    const village = document.getElementById("regVillage").value.trim();
    const district = document.getElementById("regDistrict").value.trim();
    const password = document.getElementById("regPassword").value;
    const confirm_password = document.getElementById("regConfirmPassword").value;

    if (password !== confirm_password) {
      this.showToast("Passwords do not match.", "error");
      return;
    }

    try {
      const res = await api.register({
        full_name,
        phone_number,
        village,
        district,
        preferred_language: i18n.getLanguage(),
        password,
        confirm_password
      });

      this.closeModal("authModal");
      this.checkAuthState();
      this.showToast(`Account registered successfully! Welcome ${res.user.full_name}.`, "success");

      // If equipment detail modal is open, refresh it with new user's context
      const detailModal = document.getElementById("detailModal");
      if (this.activeEquipmentDetail && detailModal && detailModal.classList.contains("active")) {
        await this.openEquipmentDetail(this.activeEquipmentDetail.id);
      } else {
        this.navigate("dashboard");
      }
    } catch (err) {
      this.showToast(err.message, "error");
    }
  },

  handleAuthExpired(message, opts = {}) {
    // Called by api.request() when a 401 is received for a previously-authenticated session.
    if (this._handlingAuthExpired) return;
    this._handlingAuthExpired = true;
    try {
      this.checkAuthState();
      const msg = message || "Your session expired. Please sign in again.";
      this.showToast(msg, "info");

      // Close modals that may contain stale user-specific actions
      this.closeModal("detailModal");
      this.closeModal("editEquipmentModal");

      const wasProtectedView = this.currentView === "dashboard" || this.currentView === "list";
      if (wasProtectedView) {
        this.currentView = "home";
        this.navigate("home");
      }

      // Prompt sign-in when the user was on a protected view or explicitly needs to re-auth.
      if (wasProtectedView || opts.promptLogin) {
        this.openAuthModal("login");
      }
    } finally {
      this._handlingAuthExpired = false;
    }
  },

  handleLogout() {
    api.clearSession();
    this.checkAuthState();
    this.showToast("Logged out successfully.", "info");

    // If detail modal is open, refresh it with unauthenticated state
    const detailModal = document.getElementById("detailModal");
    if (this.activeEquipmentDetail && detailModal && detailModal.classList.contains("active")) {
      this.openEquipmentDetail(this.activeEquipmentDetail.id);
    } else {
      this.navigate("home");
    }
  },

  async selectDemoUser(phone, password = "farmer123") {
    const phoneInput = document.getElementById("loginPhone");
    const passInput = document.getElementById("loginPassword");
    const errBox = document.getElementById("loginError");
    if (errBox) errBox.style.display = "none";
    if (phoneInput) phoneInput.value = phone;
    if (passInput) passInput.value = password;

    const btnSubmit = document.getElementById("btnLoginSubmit") || document.querySelector("#loginForm button[type='submit']");
    const originalText = btnSubmit ? btnSubmit.textContent : "Sign In";
    if (btnSubmit) {
      btnSubmit.disabled = true;
      btnSubmit.textContent = "Signing In...";
    }

    try {
      const res = await api.login(phone, password);
      this.closeModal("authModal");
      this.checkAuthState();
      this.showToast(`Signed in as ${res.user.full_name} (${res.user.village})`, "success");

      const detailModal = document.getElementById("detailModal");
      if (this.activeEquipmentDetail && detailModal && detailModal.classList.contains("active")) {
        await this.openEquipmentDetail(this.activeEquipmentDetail.id);
      } else if (this.currentView === "dashboard") {
        this.loadDashboard();
      } else {
        this.navigate(this.currentView === "home" ? "dashboard" : this.currentView);
      }
    } catch (err) {
      if (errBox) {
        errBox.textContent = err.message || "Sign in failed. Please check credentials.";
        errBox.style.display = "block";
      }
      this.showToast(err.message || "Failed to sign in.", "error");
    } finally {
      if (btnSubmit) {
        btnSubmit.disabled = false;
        btnSubmit.textContent = originalText;
      }
    }
  },

  async quickSwitch(phone, password = "farmer123") {
    return await this.selectDemoUser(phone, password);
  },

  // Home Screen Featureds
  async loadFeaturedEquipment() {
    const grid = document.getElementById("homeFeaturedGrid");
    if (!grid) return;

    try {
      const items = await api.getEquipment();
      if (!items || items.length === 0) {
        grid.innerHTML = `
          <div class="empty-state" style="grid-column: 1 / -1;">
            <div class="empty-icon">🌾</div>
            <div class="empty-title">No Machinery Listed Yet</div>
            <div class="empty-desc">Be the first farmer to list your agricultural equipment!</div>
            <button class="btn btn-primary" onclick="app.navigate('list')">List Your Machinery</button>
          </div>
        `;
        return;
      }

      // Display up to 6 featured machines
      grid.innerHTML = items.slice(0, 6).map(eq => this.renderEquipmentCard(eq)).join("");
    } catch (err) {
      grid.innerHTML = `<p style="color:var(--status-rejected);">Failed to load equipment: ${err.message}</p>`;
    }
  },

  handleHomeSearch() {
    const keyword = document.getElementById("homeSearchInput").value.trim();
    const category = document.getElementById("homeCategorySelect").value;
    const village = document.getElementById("homeVillageInput").value.trim();

    // Copy to find page filters
    document.getElementById("findSearchKeyword").value = keyword;
    document.getElementById("findFilterCategory").value = category;
    document.getElementById("findFilterVillage").value = village;

    this.navigate("find");
  },

  // Find Screen Search & Filters
  async applyFindFilters() {
    const grid = document.getElementById("findResultsGrid");
    if (!grid) return;

    grid.innerHTML = `<p style="padding: 2rem; color: var(--neutral-600);">Loading machinery listings across villages...</p>`;

    const filters = {
      search: document.getElementById("findSearchKeyword").value.trim(),
      category: document.getElementById("findFilterCategory").value,
      village: document.getElementById("findFilterVillage").value.trim(),
      district: document.getElementById("findFilterDistrict").value.trim(),
      max_price: parseFloat(document.getElementById("findFilterMaxPrice").value) || null
    };

    try {
      const items = await api.getEquipment(filters);
      if (!items || items.length === 0) {
        grid.innerHTML = `
          <div class="empty-state" style="grid-column: 1 / -1;">
            <div class="empty-icon">🔍</div>
            <div class="empty-title" data-i18n="noEquipFound">${i18n.t("noEquipFound")}</div>
            <div class="empty-desc">Try clearing village filters or choosing a different machinery category.</div>
            <button class="btn btn-secondary btn-sm" onclick="app.resetFindFilters()">Clear Filters</button>
          </div>
        `;
        return;
      }

      grid.innerHTML = items.map(eq => this.renderEquipmentCard(eq)).join("");
    } catch (err) {
      grid.innerHTML = `<p style="color:var(--status-rejected);">Error searching equipment: ${err.message}</p>`;
    }
  },

  resetFindFilters() {
    document.getElementById("findSearchKeyword").value = "";
    document.getElementById("findFilterCategory").value = "all";
    document.getElementById("findFilterVillage").value = "";
    document.getElementById("findFilterDistrict").value = "";
    document.getElementById("findFilterMaxPrice").value = "";
    this.applyFindFilters();
  },

  // Equipment Card HTML Generator
  renderEquipmentCard(eq) {
    const imgUrl = eq.image_url || CATEGORY_IMAGES[eq.category] || CATEGORY_IMAGES["Other"];
    const operatorBadge = eq.operator_included 
      ? `<span class="operator-badge">${i18n.t("operatorIncluded")}</span>` 
      : `<span class="operator-badge" style="background-color:rgba(0,0,0,0.6);">${i18n.t("noOperator")}</span>`;

    const hasBookings = eq.booked_slots && eq.booked_slots.length > 0;
    const bookedBadge = hasBookings 
      ? `<span style="background-color:var(--status-rejected-bg); color:var(--status-rejected); font-size:0.75rem; font-weight:700; padding:0.2rem 0.5rem; border-radius:var(--radius-full);">🚫 Has Confirmed Bookings</span>` 
      : `<span style="background-color:var(--status-accepted-bg); color:var(--status-accepted); font-size:0.75rem; font-weight:700; padding:0.2rem 0.5rem; border-radius:var(--radius-full);">✓ Available for Rent</span>`;

    return `
      <div class="equipment-card">
        <div class="equipment-img-container">
          <img class="equipment-img" src="${this.escapeHtml(imgUrl)}" alt="${this.escapeHtml(eq.name)}" loading="lazy" onerror="this.src='${CATEGORY_IMAGES["Other"]}'">
          <span class="equipment-category-badge">${this.escapeHtml(eq.category)}</span>
          ${operatorBadge}
        </div>
        <div class="equipment-body">
          <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:0.35rem;">
            <h3 class="equipment-name" style="margin-bottom:0;">${this.escapeHtml(eq.name)}</h3>
          </div>
          <div style="margin-bottom:0.5rem;">${bookedBadge}</div>
          <div class="equipment-loc">
            <span>📍</span>
            <span><strong>${this.escapeHtml(eq.village)}</strong> (${this.escapeHtml(eq.district)})</span>
          </div>
          <p style="font-size:0.85rem; color:var(--neutral-600); margin-bottom:0.75rem; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden;">
            ${this.escapeHtml(eq.description || "Well-maintained machinery ready for farm operations.")}
          </p>
          <div class="equipment-rate">
            ₹${eq.rental_price} <span>/ ${this.escapeHtml(eq.pricing_unit)}</span>
          </div>
        </div>
        <div class="equipment-footer">
          <span class="equipment-owner-tag">
            Owner: <strong>${this.escapeHtml(eq.owner.full_name.split(" ")[0])}</strong>
          </span>
          <button class="btn btn-primary btn-sm" onclick="app.openEquipmentDetail(${eq.id})">
            ${i18n.t("viewDetailsBtn")}
          </button>
        </div>
      </div>
    `;
  },

  // Equipment Detail & Rental Request Modal
  async openEquipmentDetail(id) {
    try {
      const eq = await api.getEquipmentById(id);
      this.activeEquipmentDetail = eq;

      document.getElementById("modalEqTitle").textContent = eq.name;
      const img = document.getElementById("modalEqImage");
      img.src = eq.image_url || CATEGORY_IMAGES[eq.category] || CATEGORY_IMAGES["Other"];
      img.onerror = () => { img.src = CATEGORY_IMAGES["Other"]; };

      document.getElementById("modalEqRate").innerHTML = `₹${eq.rental_price} <span style="font-size:0.85rem; color:var(--neutral-600); font-weight:normal;">/ ${this.escapeHtml(eq.pricing_unit)}</span>`;
      document.getElementById("modalEqOperatorBadge").textContent = eq.operator_included ? "Driver/Operator Included" : "Machinery Only (No Operator)";
      document.getElementById("modalEqOperatorBadge").className = `status-pill ${eq.operator_included ? "status-accepted" : "status-pending"}`;

      document.getElementById("modalEqCategory").textContent = eq.category;
      document.getElementById("modalEqVillage").textContent = eq.village;
      document.getElementById("modalEqDistrict").textContent = eq.district;
      document.getElementById("modalEqOwner").textContent = `${eq.owner.full_name} (${eq.owner.village})`;
      document.getElementById("modalEqServiceArea").textContent = eq.service_area || "Local village and neighboring villages";
      document.getElementById("modalEqFuel").textContent = eq.fuel_terms;
      document.getElementById("modalEqTransport").textContent = eq.transportation_terms;
      document.getElementById("modalEqDescription").textContent = eq.description || "No extra notes specified by owner.";

      // Display booked / unavailable schedule
      const bookedBox = document.getElementById("modalBookedSlotsContainer");
      const bookedList = document.getElementById("modalBookedSlotsList");
      if (eq.booked_slots && eq.booked_slots.length > 0) {
        bookedBox.style.display = "block";
        bookedList.innerHTML = eq.booked_slots.map(s => `
          <li><strong>${this.formatDateTime(s.start_datetime)}</strong> to <strong>${this.formatDateTime(s.end_datetime)}</strong></li>
        `).join("");
      } else {
        bookedBox.style.display = "none";
      }

      // Rental Form Setup
      document.getElementById("reqEquipmentId").value = eq.id;
      const currentUser = api.getUser();
      const ownNotice = document.getElementById("ownEquipmentNotice");
      const btnSubmit = document.getElementById("btnSubmitRental");

      // Set default requested location to current user's village
      if (currentUser && currentUser.village) {
        document.getElementById("reqLocation").value = `${currentUser.village} farm fields`;
      } else {
        document.getElementById("reqLocation").value = "";
      }

      // Check if current user owns this equipment
      const isOwner = currentUser && Number(currentUser.id) === Number(eq.owner_id);
      if (isOwner) {
        ownNotice.style.display = "block";
        btnSubmit.disabled = true;
        btnSubmit.style.opacity = "0.5";

        const otherFarmers = [
          { name: "Ningappa Patil", phone: "9845023456", village: "Bidadi" },
          { name: "Basavaraju Gowda", phone: "9845012345", village: "Harohalli" },
          { name: "Shankarappa Nayak", phone: "9845034567", village: "Kanakapura" },
          { name: "Mahadevamma Reddy", phone: "9845045678", village: "Magadi" }
        ].filter(f => f.village !== eq.village);

        ownNotice.innerHTML = `
          <div style="font-weight:700; margin-bottom:0.35rem; color:var(--primary-900);">
            ℹ️ You are signed in as <strong>${this.escapeHtml(currentUser.full_name)}</strong> (${this.escapeHtml(currentUser.village)}).
          </div>
          <div style="font-size:0.85rem; color:var(--neutral-700); margin-bottom:0.75rem;">
            You are the owner of this equipment. Farmers cannot rent their own machinery. To test requesting this machine, switch to a farmer from another village:
          </div>
          <div style="display:flex; gap:0.5rem; flex-wrap:wrap;">
            ${otherFarmers.map(f => `
              <button type="button" class="btn btn-secondary btn-sm" onclick="app.quickSwitch('${f.phone}')" style="font-size:0.8rem; padding:0.3rem 0.6rem; cursor:pointer;">
                🔄 Switch to ${this.escapeHtml(f.name.split(" ")[0])} (${this.escapeHtml(f.village)})
              </button>
            `).join("")}
          </div>
        `;
      } else {
        ownNotice.style.display = "none";
        ownNotice.innerHTML = `ℹ️ You are the owner of this equipment. You cannot rent your own machinery.`;
        btnSubmit.disabled = false;
        btnSubmit.style.opacity = "1";
      }

      const modal = document.getElementById("detailModal");
      modal.classList.add("active");
    } catch (err) {
      this.showToast("Could not load equipment details: " + err.message, "error");
    }
  },

  // Rental Request Submission
  async handleRentalSubmit(event) {
    event.preventDefault();

    if (!api.isAuthenticated()) {
      this.showToast("Please sign in or create an account to request machinery rental.", "info");
      this.openAuthModal("login");
      return;
    }

    const equipment_id = parseInt(document.getElementById("reqEquipmentId").value);
    const start_val = document.getElementById("reqStartDate").value;
    const end_val = document.getElementById("reqEndDate").value;
    const requested_location = document.getElementById("reqLocation").value.trim();
    const message = document.getElementById("reqMessage").value.trim();

    if (!start_val || !end_val) {
      this.showToast("Please select both start and end rental dates.", "error");
      return;
    }

    const startDate = new Date(start_val);
    const endDate = new Date(end_val);

    if (endDate <= startDate) {
      this.showToast("Rental end time must be after the start time.", "error");
      return;
    }

    // Client-side check against confirmed bookings:
    if (this.activeEquipmentDetail && this.activeEquipmentDetail.booked_slots) {
      for (const slot of this.activeEquipmentDetail.booked_slots) {
        const slotStart = new Date(slot.start_datetime);
        const slotEnd = new Date(slot.end_datetime);
        // Overlap formula: slotStart < endDate && startDate < slotEnd
        if (slotStart < endDate && startDate < slotEnd) {
          const overlapMsg = `Cannot book: This machinery is already booked from ${this.formatDateTime(slot.start_datetime)} to ${this.formatDateTime(slot.end_datetime)}. Please select a different time.`;
          this.showToast(overlapMsg, "error");
          return;
        }
      }
    }

    try {
      await api.createRentalRequest({
        equipment_id,
        start_datetime: startDate.toISOString(),
        end_datetime: endDate.toISOString(),
        requested_location,
        message: message || null
      });


      this.closeModal("detailModal");
      this.showToast("Rental request submitted successfully! Status is Pending owner review.", "success");
      this.navigate("dashboard", "my-requests");
    } catch (err) {
      this.showToast(err.message, "error");
    }
  },

  // Show a preview of the photo chosen in the listing form.
  previewEquipmentImage(event) {
    const preview = document.getElementById("newEqImagePreview");
    if (!preview) return;
    const file = event && event.target && event.target.files && event.target.files[0];
    if (!file) {
      preview.style.display = "none";
      preview.removeAttribute("src");
      return;
    }
    preview.src = URL.createObjectURL(file);
    preview.style.display = "block";
  },

  // Add Equipment Submission
  async handleCreateEquipment(event) {
    event.preventDefault();

    if (!api.isAuthenticated()) {
      this.showToast("Please sign in to list equipment.", "info");
      this.openAuthModal("login");
      return;
    }

    const payload = {
      name: document.getElementById("newEqName").value.trim(),
      category: document.getElementById("newEqCategory").value,
      pricing_unit: document.getElementById("newEqPricingUnit").value,
      rental_price: parseFloat(document.getElementById("newEqPrice").value),
      village: document.getElementById("newEqVillage").value.trim(),
      district: document.getElementById("newEqDistrict").value.trim(),
      service_area: document.getElementById("newEqServiceArea").value.trim(),
      operator_included: document.getElementById("newEqOperator").checked,
      fuel_terms: document.getElementById("newEqFuel").value.trim(),
      transportation_terms: document.getElementById("newEqTransport").value.trim(),
      description: document.getElementById("newEqDesc").value.trim() || null
    };

    try {
      // Upload the chosen photo first (if any); the returned URL is stored as
      // image_url, so farmers see the owner's actual machinery photo. With no
      // file chosen, image_url stays null and the usual default picture shows.
      const imageFileEl = document.getElementById("newEqImageFile");
      const imageFile = imageFileEl && imageFileEl.files && imageFileEl.files[0];
      payload.image_url = imageFile ? (await api.uploadImage(imageFile)).url : null;

      await api.createEquipment(payload);
      document.getElementById("createEquipmentForm").reset();
      const preview = document.getElementById("newEqImagePreview");
      if (preview) { preview.style.display = "none"; preview.removeAttribute("src"); }
      this.showToast("Machinery listing published successfully!", "success");
      this.navigate("dashboard", "my-listings");
    } catch (err) {
      this.showToast(err.message, "error");
    }
  },

  // Dashboard Loader & Tabs
  async loadDashboard() {
    if (!api.isAuthenticated()) return;

    try {
      const results = await Promise.allSettled([
        api.getMyListings(),
        api.getMyRequests(),
        api.getRequestsReceived(),
        api.getMyBookings()
      ]);

      // If auth expired mid-load, handleAuthExpired() (triggered by api.request) already handled UI.
      const firstRejected = results.find(r => r.status === "rejected");
      if (firstRejected && firstRejected.reason && firstRejected.reason.status === 401) {
        return;
      }
      if (firstRejected) {
        throw firstRejected.reason;
      }

      const [listings, myRequests, requestsReceived, bookings] = results.map(r => r.value);

      // Update Summary Stat Badges
      document.getElementById("statListings").textContent = listings.length;
      document.getElementById("statRequestsSent").textContent = myRequests.filter(r => r.status === "Pending").length;
      document.getElementById("statRequestsReceived").textContent = requestsReceived.filter(r => r.status === "Pending").length;
      document.getElementById("statBookings").textContent = bookings.renting.length + bookings.providing.length;

      // Render Tab 1: My Listings
      this.renderMyListings(listings);

      // Render Tab 2: My Requests Sent
      this.renderMyRequests(myRequests);

      // Render Tab 3: Requests Received
      this.renderRequestsReceived(requestsReceived);

      // Render Tab 4: Bookings
      this.renderBookings(bookings);

      // Tab 5: Profile Data
      const user = api.getUser();
      if (user) {
        document.getElementById("profName").value = user.full_name;
        document.getElementById("profPhone").value = user.phone_number;
        document.getElementById("profVillage").value = user.village;
        document.getElementById("profDistrict").value = user.district;
        document.getElementById("profLang").value = user.preferred_language || "en";
      }
    } catch (err) {
      this.showToast("Failed loading dashboard data: " + err.message, "error");
    }
  },

  switchDashTab(tabId) {
    document.querySelectorAll(".dash-tab").forEach(t => t.classList.remove("active"));
    document.querySelectorAll(".dash-tab-pane").forEach(p => p.style.display = "none");

    const tabBtn = document.getElementById(`tabBtn-${tabId}`);
    if (tabBtn) tabBtn.classList.add("active");

    const pane = document.getElementById(`dashTab-${tabId}`);
    if (pane) pane.style.display = "block";
  },

  renderMyListings(listings) {
    const container = document.getElementById("myListingsContainer");
    if (!listings || listings.length === 0) {
      container.innerHTML = `
        <div class="empty-state">
          <div class="empty-icon">🚜</div>
          <div class="empty-title" data-i18n="noListingsYet">${i18n.t("noListingsYet")}</div>
          <div class="empty-desc">List a tractor, harvester, or rotavator so other farmers can request it.</div>
          <button class="btn btn-primary btn-sm" onclick="app.navigate('list')">+ Add Equipment</button>
        </div>
      `;
      return;
    }

    container.innerHTML = listings.map(eq => `
      <div class="booking-card">
        <div class="booking-header">
          <div>
            <div class="booking-equip-title">${this.escapeHtml(eq.name)}</div>
            <div style="font-size:0.85rem; color:var(--neutral-600);">
              ${this.escapeHtml(eq.category)} | Base: ${this.escapeHtml(eq.village)} (${this.escapeHtml(eq.district)})
            </div>
          </div>
          <div>
            <span class="status-pill ${eq.is_active ? 'status-accepted' : 'status-cancelled'}">
              ${eq.is_active ? 'Active' : 'Inactive'}
            </span>
          </div>
        </div>
        <div class="booking-details-grid">
          <div>Rate: <strong>₹${eq.rental_price} / ${this.escapeHtml(eq.pricing_unit)}</strong></div>
          <div>Operator: <strong>${eq.operator_included ? 'Included' : 'No operator'}</strong></div>
          <div>Service Area: <strong>${this.escapeHtml(eq.service_area)}</strong></div>
          <div>Fuel: <strong>${this.escapeHtml(eq.fuel_terms)}</strong></div>
        </div>
        <div class="booking-actions">
          <button class="btn btn-secondary btn-sm" onclick="app.openEditEquipment(${eq.id})">Edit Details</button>
          <button class="btn btn-danger btn-sm" onclick="app.handleDeleteEquipment(${eq.id})">Delete Listing</button>
        </div>
      </div>
    `).join("");
  },

  renderMyRequests(requests) {
    const container = document.getElementById("myRequestsContainer");
    if (!requests || requests.length === 0) {
      container.innerHTML = `
        <div class="empty-state">
          <div class="empty-icon">📨</div>
          <div class="empty-title" data-i18n="noRequestsYet">${i18n.t("noRequestsYet")}</div>
          <div class="empty-desc">Find machinery in nearby villages and submit a rental request.</div>
          <button class="btn btn-primary btn-sm" onclick="app.navigate('find')">Discover Machinery</button>
        </div>
      `;
      return;
    }

    container.innerHTML = requests.map(r => {
      const statusClass = `status-${r.status.toLowerCase()}`;
      const contactInfo = r.status === "Accepted" && r.equipment.owner.phone_number
        ? `<div style="margin-top:0.5rem; color:var(--primary-800); font-weight:600;">📞 Owner Contact: ${this.escapeHtml(r.equipment.owner.phone_number)}</div>`
        : "";

      return `
        <div class="booking-card">
          <div class="booking-header">
            <div>
              <div class="booking-equip-title">${this.escapeHtml(r.equipment.name)}</div>
              <div style="font-size:0.85rem; color:var(--neutral-600);">
                Owner: <strong>${this.escapeHtml(r.equipment.owner.full_name)}</strong> (${this.escapeHtml(r.equipment.owner.village)})
              </div>
            </div>
            <div>
              <span class="status-pill ${statusClass}">${r.status}</span>
            </div>
          </div>
          <div class="booking-details-grid">
            <div>From: <strong>${this.formatDateTime(r.start_datetime)}</strong></div>
            <div>To: <strong>${this.formatDateTime(r.end_datetime)}</strong></div>
            <div>Farm Location: <strong>${this.escapeHtml(r.requested_location)}</strong></div>
            <div>Rate: <strong>₹${r.equipment.rental_price} / ${this.escapeHtml(r.equipment.pricing_unit)}</strong></div>
          </div>
          ${r.message ? `<div style="font-size:0.85rem; color:var(--neutral-700); margin-bottom:0.75rem;"><strong>Note:</strong> ${this.escapeHtml(r.message)}</div>` : ''}
          ${contactInfo}
          <div class="booking-actions">
            ${r.status === "Pending" ? `
              <button class="btn btn-danger btn-sm" onclick="app.handleCancelRental(${r.id})">Cancel Request</button>
            ` : ''}
            ${r.status === "Accepted" ? `
              <button class="btn btn-secondary btn-sm" onclick="app.handleCompleteRental(${r.id})">Mark Work Done</button>
            ` : ''}
          </div>
        </div>
      `;
    }).join("");
  },

  renderRequestsReceived(requests) {
    const container = document.getElementById("requestsReceivedContainer");
    if (!requests || requests.length === 0) {
      container.innerHTML = `
        <div class="empty-state">
          <div class="empty-icon">📥</div>
          <div class="empty-title" data-i18n="noRequestsReceivedYet">${i18n.t("noRequestsReceivedYet")}</div>
          <div class="empty-desc">When farmers request your machinery, their booking requests will appear here.</div>
        </div>
      `;
      return;
    }

    container.innerHTML = requests.map(r => {
      const statusClass = `status-${r.status.toLowerCase()}`;
      const contactInfo = r.status === "Accepted" && r.renter.phone_number
        ? `<div style="margin-top:0.5rem; color:var(--primary-800); font-weight:600;">📞 Renter Contact: ${this.escapeHtml(r.renter.phone_number)}</div>`
        : "";

      return `
        <div class="booking-card">
          <div class="booking-header">
            <div>
              <div class="booking-equip-title">${this.escapeHtml(r.equipment.name)}</div>
              <div style="font-size:0.85rem; color:var(--neutral-700);">
                Requesting Farmer: <strong>${this.escapeHtml(r.renter.full_name)}</strong> from <strong>${this.escapeHtml(r.renter.village)}</strong>
              </div>
            </div>
            <div>
              <span class="status-pill ${statusClass}">${r.status}</span>
            </div>
          </div>
          <div class="booking-details-grid">
            <div>Required Start: <strong>${this.formatDateTime(r.start_datetime)}</strong></div>
            <div>Required End: <strong>${this.formatDateTime(r.end_datetime)}</strong></div>
            <div>Farm Location: <strong>${this.escapeHtml(r.requested_location)}</strong></div>
            <div>Rental Income: <strong>₹${r.equipment.rental_price} / ${this.escapeHtml(r.equipment.pricing_unit)}</strong></div>
          </div>
          ${r.message ? `<div style="font-size:0.85rem; color:var(--neutral-700); margin-bottom:0.75rem;"><strong>Work Description:</strong> ${this.escapeHtml(r.message)}</div>` : ''}
          ${contactInfo}
          <div class="booking-actions">
            ${r.status === "Pending" ? `
              <button class="btn btn-primary btn-sm" onclick="app.handleAcceptRental(${r.id})">Accept Request</button>
              <button class="btn btn-danger btn-sm" onclick="app.handleRejectRental(${r.id})">Reject</button>
            ` : ''}
            ${r.status === "Accepted" ? `
              <button class="btn btn-secondary btn-sm" onclick="app.handleCompleteRental(${r.id})">Mark Work Done</button>
            ` : ''}
          </div>
        </div>
      `;
    }).join("");
  },

  renderBookings(bookings) {
    const rentingCont = document.getElementById("bookingsRentingContainer");
    const providingCont = document.getElementById("bookingsProvidingContainer");

    // Renting
    if (!bookings.renting || bookings.renting.length === 0) {
      rentingCont.innerHTML = `<p style="font-size:0.9rem; color:var(--neutral-600); padding:0.5rem 0;">No active machinery rented from other farmers.</p>`;
    } else {
      rentingCont.innerHTML = bookings.renting.map(b => this.renderBookingCard(b, "renting")).join("");
    }

    // Providing
    if (!bookings.providing || bookings.providing.length === 0) {
      providingCont.innerHTML = `<p style="font-size:0.9rem; color:var(--neutral-600); padding:0.5rem 0;">No active machinery bookings provided to other farmers.</p>`;
    } else {
      providingCont.innerHTML = bookings.providing.map(b => this.renderBookingCard(b, "providing")).join("");
    }
  },

  renderBookingCard(b, type) {
    const isRenting = type === "renting";
    const counterpartName = isRenting ? b.equipment.owner.full_name : b.renter.full_name;
    const counterpartVillage = isRenting ? b.equipment.owner.village : b.renter.village;
    const counterpartPhone = isRenting ? b.equipment.owner.phone_number : b.renter.phone_number;

    return `
      <div class="booking-card">
        <div class="booking-header">
          <div>
            <div class="booking-equip-title">${this.escapeHtml(b.equipment.name)}</div>
            <div style="font-size:0.85rem; color:var(--neutral-600);">
              ${isRenting ? 'Machinery Owner' : 'Renter'}: <strong>${this.escapeHtml(counterpartName)}</strong> (${this.escapeHtml(counterpartVillage)})
            </div>
          </div>
          <div>
            <span class="status-pill status-${b.status.toLowerCase()}">${b.status}</span>
          </div>
        </div>
        <div class="booking-details-grid">
          <div>Start: <strong>${this.formatDateTime(b.start_datetime)}</strong></div>
          <div>End: <strong>${this.formatDateTime(b.end_datetime)}</strong></div>
          <div>Location: <strong>${this.escapeHtml(b.requested_location)}</strong></div>
          <div>Direct Phone: <strong>${counterpartPhone ? this.escapeHtml(counterpartPhone) : 'Coordinated'}</strong></div>
        </div>
        <div class="booking-actions">
          ${b.status === "Accepted" ? `
            <button class="btn btn-secondary btn-sm" onclick="app.handleCompleteRental(${b.id})">Mark Work Completed</button>
          ` : ''}
        </div>
      </div>
    `;
  },

  // Owner Actions: Accept, Reject, Complete, Cancel
  async handleAcceptRental(id) {
    try {
      await api.acceptRequest(id);
      this.showToast("Rental request accepted! Confirmed booking created.", "success");
      this.loadDashboard();
    } catch (err) {
      // Handles 409 Conflict with clear message
      this.showToast(err.message, "error");
    }
  },

  async handleRejectRental(id) {
    if (!confirm("Are you sure you want to reject this rental request?")) return;
    try {
      await api.rejectRequest(id);
      this.showToast("Rental request rejected.", "info");
      this.loadDashboard();
    } catch (err) {
      this.showToast(err.message, "error");
    }
  },

  async handleCancelRental(id) {
    if (!confirm("Are you sure you want to cancel this pending request?")) return;
    try {
      await api.cancelRequest(id);
      this.showToast("Rental request cancelled.", "info");
      this.loadDashboard();
    } catch (err) {
      this.showToast(err.message, "error");
    }
  },

  async handleCompleteRental(id) {
    if (!confirm("Mark this booking as finished and farm work completed?")) return;
    try {
      await api.completeBooking(id);
      this.showToast("Booking marked as completed!", "success");
      this.loadDashboard();
    } catch (err) {
      this.showToast(err.message, "error");
    }
  },

  // Edit Equipment
  async openEditEquipment(id) {
    try {
      const eq = await api.getEquipmentById(id);
      document.getElementById("editEqId").value = eq.id;
      document.getElementById("editEqName").value = eq.name;
      document.getElementById("editEqPrice").value = eq.rental_price;
      document.getElementById("editEqUnit").value = eq.pricing_unit;
      document.getElementById("editEqServiceArea").value = eq.service_area;
      document.getElementById("editEqDesc").value = eq.description || "";
      document.getElementById("editEqActive").checked = eq.is_active;

      document.getElementById("editEquipmentModal").classList.add("active");
    } catch (err) {
      this.showToast(err.message, "error");
    }
  },

  async handleUpdateEquipment(event) {
    event.preventDefault();
    const id = parseInt(document.getElementById("editEqId").value);
    const payload = {
      name: document.getElementById("editEqName").value.trim(),
      rental_price: parseFloat(document.getElementById("editEqPrice").value),
      pricing_unit: document.getElementById("editEqUnit").value,
      service_area: document.getElementById("editEqServiceArea").value.trim(),
      description: document.getElementById("editEqDesc").value.trim() || null,
      is_active: document.getElementById("editEqActive").checked
    };

    try {
      await api.updateEquipment(id, payload);
      this.closeModal("editEquipmentModal");
      this.showToast("Equipment updated successfully!", "success");
      this.loadDashboard();
    } catch (err) {
      this.showToast(err.message, "error");
    }
  },

  async handleDeleteEquipment(id) {
    if (!confirm("Are you sure you want to remove this equipment listing permanently?")) return;
    try {
      await api.deleteEquipment(id);
      this.showToast("Listing deleted.", "info");
      this.loadDashboard();
    } catch (err) {
      this.showToast(err.message, "error");
    }
  },

  // Profile Update
  async handleUpdateProfile(event) {
    event.preventDefault();
    const full_name = document.getElementById("profName").value.trim();
    const village = document.getElementById("profVillage").value.trim();
    const district = document.getElementById("profDistrict").value.trim();
    const preferred_language = document.getElementById("profLang").value;

    try {
      const updated = await api.updateProfile({
        full_name,
        village,
        district,
        preferred_language
      });
      i18n.setLanguage(preferred_language);
      this.checkAuthState();
      this.showToast("Profile updated successfully!", "success");
    } catch (err) {
      this.showToast(err.message, "error");
    }
  },

  // Modal & Toast Helpers
  closeModal(modalId) {
    const modal = document.getElementById(modalId);
    if (modal) modal.classList.remove("active");
  },

  showToast(message, type = "info") {
    const container = document.getElementById("toastContainer");
    if (!container) return;

    const toast = document.createElement("div");
    toast.className = `toast toast-${type}`;
    const icon = type === "success" ? "✓" : (type === "error" ? "⚠" : "ℹ");
    toast.innerHTML = `<span>${icon}</span> <span>${this.escapeHtml(message)}</span>`;

    container.appendChild(toast);
    setTimeout(() => {
      toast.style.opacity = "0";
      toast.style.transform = "translateX(100%)";
      toast.style.transition = "all 0.25s ease";
      setTimeout(() => toast.remove(), 250);
    }, 4000);
  },

  formatDateTime(isoString) {
    if (!isoString) return "";
    try {
      const d = new Date(isoString);
      return d.toLocaleDateString(undefined, { 
        month: "short", 
        day: "numeric", 
        year: "numeric",
        hour: "2-digit", 
        minute: "2-digit" 
      });
    } catch (e) {
      return isoString;
    }
  },

  escapeHtml(str) {
    if (!str) return "";
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }
};

// Expose app globally on window
window.app = app;

// Start application when DOM is ready
document.addEventListener("DOMContentLoaded", () => {
  app.init();
});
