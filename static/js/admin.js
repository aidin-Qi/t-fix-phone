(function () {
  const todayLocal = () => {
    const d = new Date();
    const pad = (n) => String(n).padStart(2, "0");
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
  };

  const setSelectValue = (el, value) => {
    if (!el) return;
    const val = value == null ? "" : String(value);
    if (val && ![...el.options].some((o) => o.value === val)) {
      const opt = document.createElement("option");
      opt.value = val;
      opt.textContent = val;
      el.appendChild(opt);
    }
    el.value = val;
  };

  const formatIDR = (n) => "Rp" + Number(n || 0).toLocaleString("id-ID");

  const esc = (s) =>
    String(s || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");

  const toastEl = document.getElementById("toast");
  const showToast = (msg) => {
    toastEl.textContent = msg;
    toastEl.classList.remove("hidden");
    clearTimeout(window.__toastTimer);
    window.__toastTimer = setTimeout(() => toastEl.classList.add("hidden"), 3000);
  };

  // ==================== NON-BLUR SIDE MENU NAVIGATION (MOBILE & DESKTOP) ====================
  const admSidebar = document.getElementById("adm-sidebar");
  const admOpenBtn = document.getElementById("adm-open-menu");
  const admCloseBtn = document.getElementById("adm-close-menu");
  const admHeading = document.getElementById("admin-view-heading");

  const openAdmMenu = () => {
    if (!admSidebar) return;
    admSidebar.classList.add("open");
    document.body.classList.add("side-menu-open");
    admOpenBtn && admOpenBtn.setAttribute("aria-expanded", "true");
  };

  const closeAdmMenu = () => {
    admSidebar && admSidebar.classList.remove("open");
    document.body.classList.remove("side-menu-open");
    admOpenBtn && admOpenBtn.setAttribute("aria-expanded", "false");
  };

  if (admOpenBtn) {
    admOpenBtn.addEventListener("click", () => {
      if (admSidebar && admSidebar.classList.contains("open")) {
        closeAdmMenu();
      } else {
        openAdmMenu();
      }
    });
  }
  if (admCloseBtn) admCloseBtn.addEventListener("click", closeAdmMenu);

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && admSidebar && admSidebar.classList.contains("open")) {
      closeAdmMenu();
    }
  });

  const switchView = (viewId, labelText) => {
    document.querySelectorAll("#admin-nav .side-link").forEach((b) => {
      b.classList.toggle("active", b.dataset.view === viewId);
    });
    document.querySelectorAll(".admin-view").forEach((v) => {
      v.classList.toggle("hidden", v.id !== viewId);
    });
    if (labelText && admHeading) {
      admHeading.textContent = labelText.replace(/^\d+\.\s*/, "");
    }
    if (window.innerWidth < 960) {
      closeAdmMenu();
    }
  };

  document.querySelectorAll("#admin-nav .side-link").forEach((btn) => {
    btn.addEventListener("click", () => {
      switchView(btn.dataset.view, btn.textContent.trim());
    });
  });

  // ==================== CUSTOM CONFIRM MODAL ====================
  const modal = document.getElementById("confirm-modal");
  const modalTitle = document.getElementById("modal-title");
  const modalBody = document.getElementById("modal-body");
  const modalOk = document.getElementById("modal-ok");
  const modalCancel = document.getElementById("modal-cancel");

  const confirmDialog = (title, message, okLabel = "Ya, Lanjutkan") =>
    new Promise((resolve) => {
      modalTitle.textContent = title;
      modalBody.textContent = message;
      modalOk.textContent = okLabel;
      modal.classList.remove("hidden");

      const cleanup = (result) => {
        modal.classList.add("hidden");
        modalOk.onclick = null;
        modalCancel.onclick = null;
        resolve(result);
      };

      modalOk.onclick = () => cleanup(true);
      modalCancel.onclick = () => cleanup(false);
    });

  const api = async (url, options = {}) => {
    const res = await fetch(url, options);
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      if (res.status === 401) window.location.href = "/admin/login";
      throw new Error(data.error || "Permintaan gagal.");
    }
    return data;
  };

  let currentPeriod = "weekly";
  document.querySelectorAll("[data-period]").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("[data-period]").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      currentPeriod = btn.dataset.period;
      loadReports();
    });
  });

  // ==================== MONEY HINT HELPERS (ANTI SALAH INPUT NOL) ====================
  const bindMoneyHint = (inputId, hintId) => {
    const inp = document.getElementById(inputId);
    const hint = document.getElementById(hintId);
    if (!inp || !hint) return;
    const sync = () => {
      hint.textContent = formatIDR(inp.value || 0);
    };
    inp.addEventListener("input", sync);
    sync();
    return sync;
  };

  const syncHintSvcPart = bindMoneyHint("svc-part-cost", "hint-svc-part");
  const syncHintSvcPrice = bindMoneyHint("svc-price", "hint-svc-price");
  const syncHintSvcPaid = bindMoneyHint("svc-paid-amount", "hint-svc-paid");
  const syncHintUnitBuy = bindMoneyHint("unit-buy", "hint-unit-buy");
  const syncHintUnitSell = bindMoneyHint("unit-sell", "hint-unit-sell");
  const syncHintExpUnit = bindMoneyHint("exp-unit-price", "hint-exp-unit");
  const syncHintExpAmt = bindMoneyHint("exp-amount", "hint-exp-amount");
  const syncHintResBase = bindMoneyHint("res-base-profit", "hint-res-base");
  const syncHintSpCost = bindMoneyHint("sp-cost", "hint-sp-cost");
  const syncHintCatPrice = bindMoneyHint("cat-price", "hint-cat-price");
  const syncHintUlPrice = bindMoneyHint("ul-price", "hint-ul-price");

  // ==================== LIVE PREVIEWS ====================
  const svcPartInput = document.getElementById("svc-part-cost");
  const svcPriceInput = document.getElementById("svc-price");
  const svcProfitPreview = document.getElementById("svc-profit-preview");
  const svcPayStatus = document.getElementById("svc-pay-status");
  const svcPaidAmount = document.getElementById("svc-paid-amount");

  const updateSvcPreview = () => {
    const part = Number(svcPartInput.value || 0);
    const price = Number(svcPriceInput.value || 0);
    svcProfitPreview.textContent = `Profit Bersih: ${formatIDR(price - part)}`;
    if (svcPayStatus.value === "Lunas") {
      svcPaidAmount.value = price;
    }
    syncHintSvcPart && syncHintSvcPart();
    syncHintSvcPrice && syncHintSvcPrice();
    syncHintSvcPaid && syncHintSvcPaid();
  };
  svcPartInput.addEventListener("input", updateSvcPreview);
  svcPriceInput.addEventListener("input", updateSvcPreview);
  svcPayStatus.addEventListener("change", updateSvcPreview);

  const unitBuyInput = document.getElementById("unit-buy");
  const unitSellInput = document.getElementById("unit-sell");
  const unitStatusInput = document.getElementById("unit-status");
  const unitProfitPreview = document.getElementById("unit-profit-preview");

  const updateUnitPreview = () => {
    const buy = Number(unitBuyInput.value || 0);
    const sell = Number(unitSellInput.value || 0);
    const prof = unitStatusInput.value === "Terjual" && sell > 0 ? sell - buy : 0;
    unitProfitPreview.textContent = `Profit Unit: ${formatIDR(prof)}`;
    syncHintUnitBuy && syncHintUnitBuy();
    syncHintUnitSell && syncHintUnitSell();
  };
  unitBuyInput.addEventListener("input", updateUnitPreview);
  unitSellInput.addEventListener("input", updateUnitPreview);
  unitStatusInput.addEventListener("change", updateUnitPreview);

  const resBaseInput = document.getElementById("res-base-profit");
  const resPctInput = document.getElementById("res-pct");
  const resPreview = document.getElementById("res-preview");
  const updateResPreview = () => {
    const base = Number(resBaseInput.value || 0);
    const pct = Number(resPctInput.value || 0);
    resPreview.textContent = `Alokasi: ${formatIDR(Math.round(base * (pct / 100)))}`;
    syncHintResBase && syncHintResBase();
  };
  resBaseInput.addEventListener("input", updateResPreview);
  resPctInput.addEventListener("input", updateResPreview);

  // ==================== PRESET OTOMATIS PENGELUARAN BARANG ====================
  let cachedPresets = [];
  const expItemInput = document.getElementById("exp-item-name");
  const expDeviceInput = document.getElementById("exp-device");
  const expCatInput = document.getElementById("exp-category");
  const expQtyInput = document.getElementById("exp-qty");
  const expUnitPriceInput = document.getElementById("exp-unit-price");
  const expAmountInput = document.getElementById("exp-amount");
  const expDescInput = document.getElementById("exp-desc");
  const expTotalPreview = document.getElementById("exp-total-preview");
  const expAddSparepartChk = document.getElementById("exp-add-sparepart");

  const syncExpenseTotal = (fromUnitOrQty = false) => {
    const qty = Math.max(1, Number(expQtyInput.value || 1));
    const unitP = Number(expUnitPriceInput.value || 0);
    if (fromUnitOrQty && unitP > 0) {
      expAmountInput.value = qty * unitP;
    }
    const amt = Number(expAmountInput.value || 0);
    expTotalPreview.textContent = `Total: ${formatIDR(amt)}`;
    syncHintExpUnit && syncHintExpUnit();
    syncHintExpAmt && syncHintExpAmt();
  };

  expQtyInput.addEventListener("input", () => syncExpenseTotal(true));
  expUnitPriceInput.addEventListener("input", () => syncExpenseTotal(true));
  expAmountInput.addEventListener("input", () => syncExpenseTotal(false));

  const presetQuickSelect = document.getElementById("preset-quick-select");

  const applyPresetSelection = (preset) => {
    expItemInput.value = preset.item_name;
    expCatInput.value = preset.default_category;
    if (preset.default_price > 0) {
      expUnitPriceInput.value = preset.default_price;
      syncExpenseTotal(true);
    }
    expAddSparepartChk.checked = Boolean(preset.is_sparepart);
    if (!expDescInput.value.trim()) {
      const dev = expDeviceInput.value.trim();
      expDescInput.value = dev ? `Beli ${preset.item_name} (${dev})` : `Beli ${preset.item_name}`;
    }
    if (presetQuickSelect) {
      presetQuickSelect.value = preset.item_name;
    }
  };

  if (presetQuickSelect) {
    presetQuickSelect.addEventListener("change", () => {
      const preset = cachedPresets.find((p) => p.item_name === presetQuickSelect.value);
      if (preset) applyPresetSelection(preset);
    });
  }

  expItemInput.addEventListener("input", () => {
    const found = cachedPresets.find(
      (p) => p.item_name.toLowerCase() === expItemInput.value.trim().toLowerCase()
    );
    if (found) applyPresetSelection(found);
  });

  async function loadExpensePresets() {
    const { presets, devices } = await api("/api/admin/expense-presets");
    cachedPresets = presets || [];

    document.getElementById("preset-datalist").innerHTML = cachedPresets
      .map((p) => `<option value="${esc(p.item_name)}"></option>`)
      .join("");

    document.getElementById("device-datalist").innerHTML = (devices || [])
      .map((d) => `<option value="${esc(d)}"></option>`)
      .join("");

    if (presetQuickSelect) {
      const prevVal = presetQuickSelect.value;
      presetQuickSelect.innerHTML =
        '<option value="">-- Pilih Barang yang Sering Dibeli --</option>' +
        cachedPresets
          .map(
            (p) =>
              `<option value="${esc(p.item_name)}">${esc(p.item_name)}${p.default_price ? ` (${formatIDR(p.default_price)})` : ""}</option>`
          )
          .join("");
      if (prevVal) presetQuickSelect.value = prevVal;
    }

    const mgrList = document.getElementById("preset-manage-list");
    mgrList.innerHTML = cachedPresets
      .map(
        (p) => `
      <span class="badge" style="gap:6px;">
        ${esc(p.item_name)} (${esc(p.default_category)})
        <button type="button" class="del-preset-btn" data-id="${p.id}" style="border:none;background:none;font-weight:900;cursor:pointer;">&times;</button>
      </span>`
      )
      .join("");

    mgrList.querySelectorAll(".del-preset-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          await api(`/api/admin/expense-presets/${btn.dataset.id}`, { method: "DELETE" });
          showToast("Opsi barang dihapus.");
          loadExpensePresets();
        } catch (err) {
          showToast(err.message);
        }
      });
    });
  }

  document.getElementById("btn-toggle-preset-mgr").addEventListener("click", () => {
    document.getElementById("preset-manager").classList.toggle("hidden");
  });

  document.getElementById("btn-add-preset").addEventListener("click", async () => {
    const item_name = document.getElementById("new-preset-name").value.trim();
    const default_category = document.getElementById("new-preset-cat").value;
    const default_price = Number(document.getElementById("new-preset-price").value || 0);
    if (!item_name) {
      showToast("Masukkan nama barang baru terlebih dahulu.");
      return;
    }
    try {
      const res = await api("/api/admin/expense-presets", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          item_name,
          default_category,
          default_price,
          is_sparepart: default_category === "Pengadaan Sparepart",
        }),
      });
      document.getElementById("new-preset-name").value = "";
      document.getElementById("new-preset-price").value = "0";
      await loadExpensePresets();
      if (res.preset) applyPresetSelection(res.preset);
      showToast(res.message);
    } catch (err) {
      showToast(err.message);
    }
  });

  // ==================== EDIT RESETTERS ====================
  const resetServiceForm = () => {
    document.getElementById("form-service").reset();
    document.getElementById("svc-id").value = "";
    document.getElementById("svc-date").value = todayLocal();
    document.getElementById("svc-edit-banner").classList.add("hidden");
    document.getElementById("svc-form-title").textContent = "Input Transaksi Service HP";
    document.getElementById("svc-submit-btn").textContent = "Simpan Transaksi Service";
    updateSvcPreview();
  };
  document.getElementById("svc-cancel-edit").addEventListener("click", resetServiceForm);

  const resetUnitForm = () => {
    document.getElementById("form-unit").reset();
    document.getElementById("unit-id").value = "";
    document.getElementById("unit-date").value = todayLocal();
    document.getElementById("unit-edit-banner").classList.add("hidden");
    document.getElementById("unit-form-title").textContent = "Input Transaksi Jual Beli HP (Buku Terpisah)";
    document.getElementById("unit-submit-btn").textContent = "Simpan Transaksi Unit";
    updateUnitPreview();
  };
  document.getElementById("unit-cancel-edit").addEventListener("click", resetUnitForm);

  const resetExpenseForm = () => {
    document.getElementById("form-expense").reset();
    document.getElementById("exp-id").value = "";
    document.getElementById("exp-date").value = todayLocal();
    document.getElementById("exp-edit-banner").classList.add("hidden");
    document.getElementById("exp-form-title").textContent = "Catatan Pengeluaran & Pembelian Barang";
    document.getElementById("exp-submit-btn").textContent = "Catat Pengeluaran";
    if (presetQuickSelect) presetQuickSelect.value = "";
    syncExpenseTotal(false);
  };
  document.getElementById("exp-cancel-edit").addEventListener("click", resetExpenseForm);

  const resetReserveForm = () => {
    document.getElementById("form-reserve").reset();
    document.getElementById("res-id").value = "";
    document.getElementById("res-date").value = todayLocal();
    document.getElementById("res-edit-banner").classList.add("hidden");
    document.getElementById("res-form-title").textContent = "Alokasi Persentase Profit ke Dana Cadangan Darurat";
    document.getElementById("res-submit-btn").textContent = "Simpan ke Dana Cadangan";
    updateResPreview();
  };
  document.getElementById("res-cancel-edit").addEventListener("click", resetReserveForm);

  const resetSparepartForm = () => {
    document.getElementById("form-sparepart").reset();
    document.getElementById("sp-id").value = "";
    document.getElementById("sp-date").value = todayLocal();
    document.getElementById("sp-edit-banner").classList.add("hidden");
    document.getElementById("sp-form-title").textContent = "Jurnal Sparepart Sisa Belum Terpakai";
    document.getElementById("sp-submit-btn").textContent = "Tambah Barang";
    syncHintSpCost && syncHintSpCost();
  };
  document.getElementById("sp-cancel-edit").addEventListener("click", resetSparepartForm);

  // ==================== LOADERS ====================
  async function loadReports() {
    const data = await api(`/api/admin/reports?period=${currentPeriod}`);
    const s = data.summary;
    document.getElementById("kpi-service-profit").textContent = formatIDR(s.service_net_profit);
    document.getElementById("kpi-service-rev").textContent = `Omzet: ${formatIDR(s.service_revenue)}`;
    document.getElementById("kpi-part-cost").textContent = formatIDR(s.service_sparepart_cost);
    document.getElementById("kpi-service-count").textContent = `${s.service_count} transaksi service`;
    document.getElementById("kpi-unit-profit").textContent = formatIDR(s.unit_net_profit);
    document.getElementById("kpi-ops-cost").textContent = formatIDR(s.operational_expense_total);
    document.getElementById("kpi-reserve-bal").textContent = formatIDR(s.reserve_balance);
    document.getElementById("kpi-pending-due").textContent = formatIDR(s.pending_receivables);
    document.getElementById("kpi-pending-count").textContent = `${s.pending_count} belum lunas`;
    document.getElementById("reserve-balance-badge").textContent = `Saldo Cadangan: ${formatIDR(s.reserve_balance)}`;

    if (Number(resBaseInput.value || 0) === 0 && s.service_net_profit > 0 && !document.getElementById("res-id").value) {
      resBaseInput.value = s.service_net_profit;
      updateResPreview();
    }

    const breakdown = data.breakdown || [];
    const maxVal = Math.max(1, ...breakdown.map((b) => Math.max(b.service_revenue, b.service_profit)));

    document.getElementById("report-chart").innerHTML = breakdown.length
      ? breakdown
          .map(
            (b) => `
        <div class="chart-row">
          <div style="font-weight:800;">${esc(b.period_key)}</div>
          <div style="display:flex;flex-direction:column;gap:4px;">
            <div class="chart-track" title="Omzet Service">
              <div class="chart-fill gray" style="width:${Math.round((b.service_revenue / maxVal) * 100)}%;"></div>
            </div>
            <div class="chart-track" title="Profit Bersih Service">
              <div class="chart-fill" style="width:${Math.max(0, Math.round((b.service_profit / maxVal) * 100))}%;"></div>
            </div>
          </div>
          <div style="text-align:right;font-size:11.5px;">
            <div>Omzet: <strong>${formatIDR(b.service_revenue)}</strong></div>
            <div>Profit: <strong>${formatIDR(b.service_profit)}</strong></div>
          </div>
        </div>`
          )
          .join("")
      : '<p style="color:var(--muted);">Belum ada data transaksi untuk periode ini.</p>';

    document.getElementById("tbody-reports").innerHTML = breakdown
      .map(
        (b) => `
      <tr>
        <td><strong>${esc(b.period_key)}</strong></td>
        <td>${b.service_count}</td>
        <td>${formatIDR(b.service_revenue)}</td>
        <td>${formatIDR(b.sparepart_cost)}</td>
        <td><strong>${formatIDR(b.service_profit)}</strong></td>
        <td>${formatIDR(b.unit_profit)}</td>
        <td>${formatIDR(b.operational_expense)}</td>
        <td>${formatIDR(b.reserve_allocated)}</td>
      </tr>`
      )
      .join("");
  }

  async function loadServices() {
    const { items } = await api("/api/admin/services");
    const statuses = [
      "Menunggu Antrian",
      "Menunggu Sparepart",
      "Proses Pengerjaan",
      "Selesai & Siap Diambil",
    ];
    document.getElementById("tbody-services").innerHTML = items
      .map(
        (s) => {
          const waQueueMsg = `Halo Kak ${s.customer_name}, berikut Nomor Antrian service HP Anda (${s.device_model} - ${s.damage_type}):\nKode Antrian: ${s.queue_code}\nStatus saat ini: ${s.queue_status}\n\nGunakan kode tersebut pada menu "Cek Status Antrian HP" di halaman pelanggan kami. Terima kasih!`;
          const waQueueUrl = s.customer_phone
            ? `https://api.whatsapp.com/send?phone=${encodeURIComponent(s.customer_phone)}&text=${encodeURIComponent(waQueueMsg)}`
            : "";
          return `
      <tr>
        <td>
          <strong>${esc(s.queue_code)}</strong><br/>
          <span style="font-size:11px;color:var(--muted);">${esc(s.transaction_date)}</span>
          <div class="mini-actions">
            <button type="button" class="btn btn-outline btn-xs copy-qcode" data-code="${esc(s.queue_code)}">Salin</button>
            ${waQueueUrl ? `<a href="${waQueueUrl}" target="_blank" rel="noopener" class="btn btn-primary btn-xs">Kirim WA</a>` : ""}
          </div>
        </td>
        <td>
          <strong>${esc(s.customer_name)}</strong><br/>
          <span style="font-size:11px;color:var(--muted);">${esc(s.customer_phone || "-")}</span>
        </td>
        <td>
          <strong>${esc(s.device_model)}</strong><br/>
          <span style="font-size:11.5px;color:var(--muted);">${esc(s.damage_type)} (${esc(s.sparepart_supplier)})</span>
        </td>
        <td>
          <select class="select svc-status-sel" data-id="${s.id}" style="min-width:165px;padding:6px 8px;font-size:12px;">
            ${statuses.map((st) => `<option value="${st}" ${s.queue_status === st ? "selected" : ""}>${st}</option>`).join("")}
          </select>
        </td>
        <td>${formatIDR(s.sparepart_cost)}</td>
        <td>${formatIDR(s.service_price)}</td>
        <td><strong>${formatIDR(s.profit)}</strong></td>
        <td>
          <span class="badge ${s.payment_status === "Lunas" ? "badge-dark" : "badge-outline"}">${esc(s.payment_status)}</span><br/>
          <span style="font-size:11px;color:var(--muted);">${esc(s.payment_method)}</span>
        </td>
        <td>
          <div class="table-actions">
            <button type="button" class="btn btn-outline btn-xs edit-svc" data-item='${esc(JSON.stringify(s))}'>Edit</button>
            <button type="button" class="btn btn-danger-outline btn-xs del-svc" data-id="${s.id}" data-label="${esc(s.queue_code)} (${esc(s.customer_name)})" data-amt="${s.service_price}">Hapus</button>
          </div>
        </td>
      </tr>`;
        }
      )
      .join("");

    document.querySelectorAll(".copy-qcode").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText(btn.dataset.code);
          showToast(`Kode antrian ${btn.dataset.code} disalin!`);
        } catch {
          showToast(`Kode antrian: ${btn.dataset.code}`);
        }
      });
    });

    document.querySelectorAll(".svc-status-sel").forEach((sel) => {
      sel.addEventListener("change", async () => {
        try {
          await api(`/api/admin/services/${sel.dataset.id}`, {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ queue_status: sel.value }),
          });
          showToast("Status antrian diperbarui.");
        } catch (err) {
          showToast(err.message);
        }
      });
    });

    document.querySelectorAll(".edit-svc").forEach((btn) => {
      btn.addEventListener("click", () => {
        const s = JSON.parse(btn.dataset.item);
        document.getElementById("svc-id").value = s.id;
        document.getElementById("svc-date").value = s.transaction_date;
        document.getElementById("svc-customer").value = s.customer_name;
        document.getElementById("svc-phone").value = s.customer_phone || "";
        document.getElementById("svc-device").value = s.device_model;
        setSelectValue(document.getElementById("svc-damage"), s.damage_type);
        setSelectValue(document.getElementById("svc-status"), s.queue_status);
        document.getElementById("svc-supplier").value = s.sparepart_supplier;
        document.getElementById("svc-part-cost").value = s.sparepart_cost;
        document.getElementById("svc-price").value = s.service_price;
        setSelectValue(document.getElementById("svc-pay-method"), s.payment_method);
        setSelectValue(document.getElementById("svc-pay-status"), s.payment_status);
        document.getElementById("svc-paid-amount").value = s.paid_amount;
        document.getElementById("svc-notes").value = s.notes || "";
        document.getElementById("svc-edit-label").textContent = `Mode Edit: ${s.queue_code} — ${s.customer_name}`;
        document.getElementById("svc-edit-banner").classList.remove("hidden");
        document.getElementById("svc-form-title").textContent = `Edit Transaksi Service (${s.queue_code})`;
        document.getElementById("svc-submit-btn").textContent = "Simpan Perubahan";
        updateSvcPreview();
        window.scrollTo({ top: 0, behavior: "smooth" });
      });
    });

    document.querySelectorAll(".del-svc").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const ok = await confirmDialog(
          "Hapus Transaksi Service?",
          `Transaksi ${btn.dataset.label} senilai ${formatIDR(btn.dataset.amt)} akan dipindahkan ke Riwayat Terhapus (masih bisa dipulihkan jika salah hapus).`,
          "Pindahkan ke Terhapus"
        );
        if (!ok) return;
        try {
          const res = await api(`/api/admin/services/${btn.dataset.id}`, { method: "DELETE" });
          showToast(res.message);
          refreshAll();
        } catch (err) {
          showToast(err.message);
        }
      });
    });
  }

  async function loadUnits() {
    const { items } = await api("/api/admin/units");
    document.getElementById("tbody-units").innerHTML = items
      .map(
        (u) => `
      <tr>
        <td>${esc(u.transaction_date)}</td>
        <td><strong>${esc(u.unit_name)}</strong><br/><span style="font-size:11px;color:var(--muted);">${esc(u.notes)}</span></td>
        <td>${esc(u.trade_type)}<br/><span style="font-size:11px;color:var(--muted);">${esc(u.counterparty || "-")}</span></td>
        <td>${formatIDR(u.buy_price)}</td>
        <td>${formatIDR(u.sell_price)}</td>
        <td><strong>${formatIDR(u.profit)}</strong></td>
        <td><span class="badge ${u.status === "Terjual" ? "badge-dark" : "badge-outline"}">${esc(u.status)}</span></td>
        <td>
          <div class="table-actions">
            <button type="button" class="btn btn-outline btn-xs edit-unit" data-item='${esc(JSON.stringify(u))}'>Edit</button>
            <button type="button" class="btn btn-danger-outline btn-xs del-unit" data-id="${u.id}" data-label="${esc(u.unit_name)}">Hapus</button>
          </div>
        </td>
      </tr>`
      )
      .join("");

    document.querySelectorAll(".edit-unit").forEach((btn) => {
      btn.addEventListener("click", () => {
        const u = JSON.parse(btn.dataset.item);
        document.getElementById("unit-id").value = u.id;
        document.getElementById("unit-date").value = u.transaction_date;
        document.getElementById("unit-name").value = u.unit_name;
        document.getElementById("unit-trade-type").value = u.trade_type;
        document.getElementById("unit-counterparty").value = u.counterparty || "";
        document.getElementById("unit-buy").value = u.buy_price;
        document.getElementById("unit-sell").value = u.sell_price;
        document.getElementById("unit-status").value = u.status;
        document.getElementById("unit-pay-method").value = u.payment_method;
        document.getElementById("unit-notes").value = u.notes || "";
        document.getElementById("unit-edit-label").textContent = `Mode Edit Unit: ${u.unit_name}`;
        document.getElementById("unit-edit-banner").classList.remove("hidden");
        document.getElementById("unit-form-title").textContent = `Edit Transaksi Unit (${u.unit_name})`;
        document.getElementById("unit-submit-btn").textContent = "Simpan Perubahan Unit";
        updateUnitPreview();
        window.scrollTo({ top: 0, behavior: "smooth" });
      });
    });

    document.querySelectorAll(".del-unit").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const ok = await confirmDialog(
          "Hapus Transaksi Unit?",
          `Data jual beli "${btn.dataset.label}" akan dipindahkan ke Riwayat Terhapus.`,
          "Pindahkan ke Terhapus"
        );
        if (!ok) return;
        try {
          const res = await api(`/api/admin/units/${btn.dataset.id}`, { method: "DELETE" });
          showToast(res.message);
          refreshAll();
        } catch (err) {
          showToast(err.message);
        }
      });
    });
  }

  async function loadExpensesAndReserves() {
    const [expRes, resRes] = await Promise.all([
      api("/api/admin/expenses"),
      api("/api/admin/reserves"),
    ]);

    document.getElementById("tbody-expenses").innerHTML = (expRes.items || [])
      .map(
        (e) => `
      <tr>
        <td>${esc(e.expense_date)}</td>
        <td>
          <strong>${esc(e.item_name || e.category)}</strong>
          ${e.device_model ? `<span class="badge" style="margin-left:4px;">${esc(e.device_model)}</span>` : ""}
          <br/><span style="font-size:11px;color:var(--muted);">${esc(e.description)}</span>
        </td>
        <td>${esc(e.category)}</td>
        <td>${e.quantity || 1} &times; ${formatIDR(e.unit_price || e.amount)}</td>
        <td>${esc(e.supplier || "-")}<br/><span class="badge">${esc(e.source_fund)}</span></td>
        <td><strong>${formatIDR(e.amount)}</strong></td>
        <td>
          <div class="table-actions">
            <button type="button" class="btn btn-outline btn-xs edit-exp" data-item='${esc(JSON.stringify(e))}'>Edit</button>
            <button type="button" class="btn btn-danger-outline btn-xs del-exp" data-id="${e.id}" data-label="${esc(e.item_name || e.description)}" data-amt="${e.amount}">Hapus</button>
          </div>
        </td>
      </tr>`
      )
      .join("");

    document.querySelectorAll(".edit-exp").forEach((btn) => {
      btn.addEventListener("click", () => {
        const e = JSON.parse(btn.dataset.item);
        document.getElementById("exp-id").value = e.id;
        document.getElementById("exp-date").value = e.expense_date;
        document.getElementById("exp-item-name").value = e.item_name || "";
        document.getElementById("exp-device").value = e.device_model || "";
        setSelectValue(document.getElementById("exp-category"), e.category);
        const qty = Math.max(1, Number(e.quantity || 1));
        document.getElementById("exp-qty").value = qty;
        document.getElementById("exp-unit-price").value = e.unit_price || Math.round((e.amount || 0) / qty);
        document.getElementById("exp-amount").value = e.amount;
        document.getElementById("exp-supplier").value = e.supplier || "";
        setSelectValue(document.getElementById("exp-source"), e.source_fund);
        document.getElementById("exp-desc").value = e.description || "";
        document.getElementById("exp-edit-label").textContent = `Mode Edit Pengeluaran: ${e.item_name || e.description}`;
        document.getElementById("exp-edit-banner").classList.remove("hidden");
        document.getElementById("exp-form-title").textContent = "Edit Catatan Pengeluaran / Barang";
        document.getElementById("exp-submit-btn").textContent = "Simpan Perubahan";
        syncExpenseTotal(false);
        window.scrollTo({ top: 0, behavior: "smooth" });
      });
    });

    document.querySelectorAll(".del-exp").forEach((b) =>
      b.addEventListener("click", async () => {
        const ok = await confirmDialog(
          "Hapus Catatan Pengeluaran?",
          `Pengeluaran "${b.dataset.label}" sebesar ${formatIDR(b.dataset.amt)} akan dipindahkan ke Riwayat Terhapus.`,
          "Pindahkan ke Terhapus"
        );
        if (!ok) return;
        try {
          const res = await api(`/api/admin/expenses/${b.dataset.id}`, { method: "DELETE" });
          showToast(res.message);
          refreshAll();
        } catch (err) {
          showToast(err.message);
        }
      })
    );

    document.getElementById("tbody-reserves").innerHTML = (resRes.items || [])
      .map(
        (r) => `
      <tr>
        <td>${esc(r.allocation_date)}</td>
        <td><strong>${esc(r.period_label)}</strong></td>
        <td>${formatIDR(r.base_profit)}</td>
        <td>${r.percentage}%</td>
        <td><strong>${formatIDR(r.allocated_amount)}</strong></td>
        <td>${esc(r.notes)}</td>
        <td>
          <div class="table-actions">
            <button type="button" class="btn btn-outline btn-xs edit-res" data-item='${esc(JSON.stringify(r))}'>Edit</button>
            <button type="button" class="btn btn-danger-outline btn-xs del-res" data-id="${r.id}" data-label="${esc(r.period_label)}">Hapus</button>
          </div>
        </td>
      </tr>`
      )
      .join("");

    document.querySelectorAll(".edit-res").forEach((btn) => {
      btn.addEventListener("click", () => {
        const r = JSON.parse(btn.dataset.item);
        document.getElementById("res-id").value = r.id;
        document.getElementById("res-date").value = r.allocation_date;
        document.getElementById("res-period").value = r.period_label;
        document.getElementById("res-base-profit").value = r.base_profit;
        document.getElementById("res-pct").value = r.percentage;
        document.getElementById("res-notes").value = r.notes || "";
        document.getElementById("res-edit-label").textContent = `Mode Edit Alokasi: ${r.period_label}`;
        document.getElementById("res-edit-banner").classList.remove("hidden");
        document.getElementById("res-form-title").textContent = "Edit Alokasi Dana Cadangan";
        document.getElementById("res-submit-btn").textContent = "Simpan Perubahan";
        updateResPreview();
        document.getElementById("res-form-title").scrollIntoView({ behavior: "smooth", block: "start" });
      });
    });

    document.querySelectorAll(".del-res").forEach((b) =>
      b.addEventListener("click", async () => {
        const ok = await confirmDialog(
          "Hapus Alokasi Dana Cadangan?",
          `Alokasi periode "${b.dataset.label}" akan dipindahkan ke Riwayat Terhapus.`,
          "Pindahkan ke Terhapus"
        );
        if (!ok) return;
        try {
          const res = await api(`/api/admin/reserves/${b.dataset.id}`, { method: "DELETE" });
          showToast(res.message);
          refreshAll();
        } catch (err) {
          showToast(err.message);
        }
      })
    );
  }

  async function loadPending() {
    const { unpaid_payments, spareparts } = await api("/api/admin/pending");

    document.getElementById("tbody-unpaid").innerHTML = unpaid_payments.length
      ? unpaid_payments
          .map((p) => {
            const reminderText = `Halo Kak ${p.customer_name}, kami menginformasikan status service ${p.device_model} (${p.queue_code}) saat ini: ${p.queue_status}. Sisa pembayaran yang belum dilunasi sebesar ${formatIDR(p.remaining_due)}. Terima kasih!`;
            const waLink = p.wa_phone
              ? `https://api.whatsapp.com/send?phone=${encodeURIComponent(p.wa_phone)}&text=${encodeURIComponent(reminderText)}`
              : "#";
            return `
          <tr>
            <td><strong>${esc(p.queue_code)}</strong><br/><span style="font-size:11px;color:var(--muted);">${esc(p.transaction_date)}</span></td>
            <td><strong>${esc(p.customer_name)}</strong><br/><span style="font-size:11px;color:var(--muted);">${esc(p.customer_phone || "No HP kosong")}</span></td>
            <td>${esc(p.device_model)} &mdash; ${esc(p.damage_type)}</td>
            <td>${formatIDR(p.service_price)}</td>
            <td>${formatIDR(p.paid_amount)}</td>
            <td><strong>${formatIDR(p.remaining_due)}</strong></td>
            <td>
              <div class="table-actions">
                ${
                  p.wa_phone
                    ? `<a href="${waLink}" target="_blank" rel="noopener" class="btn btn-primary btn-xs">Pengingat WA</a>`
                    : `<span class="badge">No HP kosong</span>`
                }
                <button type="button" class="btn btn-outline btn-xs mark-paid" data-id="${p.id}" data-label="${esc(p.customer_name)} (${esc(p.queue_code)})">Tandai Lunas</button>
              </div>
            </td>
          </tr>`;
          })
          .join("")
      : '<tr><td colspan="7" style="text-align:center;color:var(--muted);">Semua pembayaran service sudah lunas.</td></tr>';

    document.querySelectorAll(".mark-paid").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const ok = await confirmDialog(
          "Konfirmasi Pelunasan",
          `Tandai pembayaran ${btn.dataset.label} sebagai Lunas penuh?`,
          "Tandai Lunas"
        );
        if (!ok) return;
        try {
          await api(`/api/admin/services/${btn.dataset.id}`, {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ payment_status: "Lunas" }),
          });
          showToast("Pembayaran ditandai Lunas!");
          refreshAll();
        } catch (err) {
          showToast(err.message);
        }
      });
    });

    document.getElementById("tbody-spareparts").innerHTML = spareparts
      .map(
        (sp) => `
      <tr>
        <td>${esc(sp.recorded_date)}</td>
        <td>${esc(sp.owner_or_ref)}</td>
        <td><strong>${esc(sp.part_name)}</strong></td>
        <td>${esc(sp.device_model)}</td>
        <td>${formatIDR(sp.cost)}</td>
        <td>
          <button type="button" class="btn btn-xs ${sp.status === "Belum Terpakai" ? "btn-primary" : "btn-outline"} toggle-part" data-id="${sp.id}" data-status="${esc(sp.status)}">
            ${esc(sp.status)}
          </button>
        </td>
        <td>
          <div class="table-actions">
            <button type="button" class="btn btn-outline btn-xs edit-part" data-item='${esc(JSON.stringify(sp))}'>Edit</button>
            <button type="button" class="btn btn-danger-outline btn-xs del-part" data-id="${sp.id}" data-label="${esc(sp.part_name)} ${esc(sp.device_model)}">Hapus</button>
          </div>
        </td>
      </tr>`
      )
      .join("");

    document.querySelectorAll(".toggle-part").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const nextStatus = btn.dataset.status === "Belum Terpakai" ? "Terpakai" : "Belum Terpakai";
        try {
          await api(`/api/admin/spareparts/${btn.dataset.id}`, {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ status: nextStatus }),
          });
          showToast("Status sparepart diperbarui.");
          loadPending();
        } catch (err) {
          showToast(err.message);
        }
      });
    });

    document.querySelectorAll(".edit-part").forEach((btn) => {
      btn.addEventListener("click", () => {
        const sp = JSON.parse(btn.dataset.item);
        document.getElementById("sp-id").value = sp.id;
        document.getElementById("sp-date").value = sp.recorded_date;
        document.getElementById("sp-ref").value = sp.owner_or_ref || "";
        document.getElementById("sp-part").value = sp.part_name;
        document.getElementById("sp-device").value = sp.device_model;
        document.getElementById("sp-cost").value = sp.cost;
        setSelectValue(document.getElementById("sp-status"), sp.status);
        document.getElementById("sp-notes").value = sp.notes || "";
        document.getElementById("sp-edit-label").textContent = `Mode Edit Sparepart: ${sp.part_name} (${sp.device_model})`;
        document.getElementById("sp-edit-banner").classList.remove("hidden");
        document.getElementById("sp-form-title").textContent = "Edit Catatan Sparepart Sisa";
        document.getElementById("sp-submit-btn").textContent = "Simpan Perubahan";
        syncHintSpCost && syncHintSpCost();
        document.getElementById("sp-form-title").scrollIntoView({ behavior: "smooth", block: "start" });
      });
    });

    document.querySelectorAll(".del-part").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const ok = await confirmDialog(
          "Hapus Catatan Sparepart?",
          `Catatan "${btn.dataset.label}" akan dipindahkan ke Riwayat Terhapus.`,
          "Pindahkan ke Terhapus"
        );
        if (!ok) return;
        try {
          const res = await api(`/api/admin/spareparts/${btn.dataset.id}`, { method: "DELETE" });
          showToast(res.message);
          refreshAll();
        } catch (err) {
          showToast(err.message);
        }
      });
    });
  }

  async function loadCatalog() {
    const { items } = await api("/api/admin/catalog");
    // Update brand-datalist & device-datalist agar merek/tipe baru langsung muncul di autocomplete
    const brandDl = document.getElementById("brand-datalist");
    if (brandDl) {
      const defaults = ["Apple", "Xiaomi/Redmi", "POCO", "Oppo", "Vivo", "Samsung", "Realme", "Infinix", "Tecno", "itel", "Asus", "Huawei", "Google Pixel", "OnePlus", "Nokia"];
      const allBrands = [...new Set([...defaults, ...items.map((i) => i.brand)])].sort();
      brandDl.innerHTML = allBrands.map((b) => `<option value="${esc(b)}"></option>`).join("");
    }
    const devDl = document.getElementById("device-datalist");
    if (devDl) {
      const allDevs = [...new Set(items.map((i) => i.device_model))].sort();
      devDl.innerHTML = allDevs.map((d) => `<option value="${esc(d)}"></option>`).join("");
    }
    document.getElementById("tbody-catalog").innerHTML = items
      .map(
        (c) => `
      <tr>
        <td><strong>${esc(c.brand)}</strong></td>
        <td>${esc(c.device_model)}</td>
        <td>${esc(c.damage_type)}</td>
        <td>
          <select class="select inline-cat-type" data-id="${c.id}" style="min-width:130px;padding:6px 8px;font-size:12px;">
            <option value="pasti" ${(c.price_type || "pasti") === "pasti" ? "selected" : ""}>Harga Pasti</option>
            <option value="konsultasi" ${c.price_type === "konsultasi" ? "selected" : ""}>Konsultasi WA</option>
          </select>
        </td>
        <td>
          <div class="inline-price-edit">
            <input type="number" class="input inline-cat-price" data-id="${c.id}" value="${c.estimated_price}" min="0" style="width:110px;padding:5px 8px;font-size:12.5px;" />
            <button type="button" class="btn btn-primary btn-xs save-inline-price" data-id="${c.id}">Simpan</button>
          </div>
        </td>
        <td>${formatIDR(c.part_cost_est)}</td>
        <td>
          <div class="table-actions">
            <button type="button" class="btn btn-outline btn-xs edit-cat" data-item='${esc(JSON.stringify(c))}'>Edit</button>
            <button type="button" class="btn btn-danger-outline btn-xs del-cat" data-id="${c.id}" data-label="${esc(c.device_model)} — ${esc(c.damage_type)}">Hapus</button>
          </div>
        </td>
      </tr>`
      )
      .join("");

    document.querySelectorAll(".save-inline-price").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const id = btn.dataset.id;
        const priceEl = document.querySelector(`.inline-cat-price[data-id="${id}"]`);
        const typeEl = document.querySelector(`.inline-cat-type[data-id="${id}"]`);
        try {
          const res = await api(`/api/admin/catalog/${id}`, {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              estimated_price: Number(priceEl.value || 0),
              price_type: typeEl.value,
            }),
          });
          showToast(res.message);
          loadCatalog();
        } catch (err) {
          showToast(err.message);
        }
      });
    });

    document.querySelectorAll(".edit-cat").forEach((btn) => {
      btn.addEventListener("click", () => {
        const c = JSON.parse(btn.dataset.item);
        document.getElementById("cat-id").value = c.id;
        document.getElementById("cat-brand").value = c.brand;
        document.getElementById("cat-device").value = c.device_model;
        setSelectValue(document.getElementById("cat-damage"), c.damage_type);
        setSelectValue(document.getElementById("cat-price-type"), c.price_type || "pasti");
        document.getElementById("cat-price").value = c.estimated_price;
        document.getElementById("cat-part-cost").value = c.part_cost_est;
        document.getElementById("cat-duration").value = c.estimated_duration;
        document.getElementById("cat-notes").value = c.notes || "";
        document.getElementById("cat-submit-btn").textContent = "Update Katalog";
        document.getElementById("cat-cancel-edit").classList.remove("hidden");
        syncHintCatPrice && syncHintCatPrice();
        window.scrollTo({ top: 0, behavior: "smooth" });
      });
    });

    document.querySelectorAll(".del-cat").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const ok = await confirmDialog(
          "Hapus Item Katalog?",
          `Layanan "${btn.dataset.label}" akan dihapus dari daftar harga publik.`,
          "Hapus Item"
        );
        if (!ok) return;
        try {
          await api(`/api/admin/catalog/${btn.dataset.id}`, { method: "DELETE" });
          showToast("Item katalog dihapus.");
          loadCatalog();
        } catch (err) {
          showToast(err.message);
        }
      });
    });
  }

  const resetUnitListingForm = () => {
    document.getElementById("form-unit-listing").reset();
    document.getElementById("ul-id").value = "";
    document.getElementById("ul-edit-banner").classList.add("hidden");
    document.getElementById("ul-form-title").textContent = "Tambah Unit HP ke Etalase Pelanggan";
    document.getElementById("ul-submit-btn").textContent = "Tayangkan di Etalase Pelanggan";
    syncHintUlPrice && syncHintUlPrice();
  };
  document.getElementById("ul-cancel-edit").addEventListener("click", resetUnitListingForm);

  async function loadUnitListings() {
    const { items } = await api("/api/admin/unit-listings");
    const tbody = document.getElementById("tbody-unit-listings");
    if (!tbody) return;
    tbody.innerHTML = items.length
      ? items
          .map(
            (u) => `
      <tr>
        <td>
          <img src="${esc(u.image_url)}" alt="${esc(u.title)}" style="width:58px;height:58px;object-fit:cover;border-radius:9px;border:1px solid var(--border);display:block;" />
        </td>
        <td>
          <strong>${esc(u.title)}</strong>
          ${u.brand ? `<span class="badge" style="margin-left:4px;">${esc(u.brand)}</span>` : ""}
          <br/>
          <span style="font-size:11.5px;color:var(--muted);">${esc(u.storage_ram || "-")}${u.description ? ` &bull; ${esc(u.description)}` : ""}</span>
        </td>
        <td>${esc(u.condition || "-")}</td>
        <td><strong>${formatIDR(u.price)}</strong></td>
        <td>
          <span class="badge ${u.status === "Tersedia" ? "badge-dark" : "badge-outline"}">${esc(u.status === "Laku" ? "Sudah Laku" : "Tersedia")}</span>
        </td>
        <td>
          <div class="table-actions">
            <button type="button" class="btn ${u.status === "Tersedia" ? "btn-primary" : "btn-outline"} btn-xs toggle-ul-status" data-id="${u.id}" data-next="${u.status === "Tersedia" ? "Laku" : "Tersedia"}">
              ${u.status === "Tersedia" ? "Tandai Laku" : "Tandai Tersedia"}
            </button>
            <button type="button" class="btn btn-outline btn-xs edit-ul" data-item='${esc(JSON.stringify(u))}'>Edit</button>
            <button type="button" class="btn btn-danger-outline btn-xs del-ul" data-id="${u.id}" data-label="${esc(u.title)}">Hapus</button>
          </div>
        </td>
      </tr>`
          )
          .join("")
      : '<tr><td colspan="6" style="text-align:center;color:var(--muted);">Belum ada unit HP di etalase pelanggan.</td></tr>';

    tbody.querySelectorAll(".toggle-ul-status").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          const res = await api(`/api/admin/unit-listings/${btn.dataset.id}`, {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ status: btn.dataset.next }),
          });
          showToast(res.message);
          loadUnitListings();
        } catch (err) {
          showToast(err.message);
        }
      });
    });

    tbody.querySelectorAll(".edit-ul").forEach((btn) => {
      btn.addEventListener("click", () => {
        const u = JSON.parse(btn.dataset.item);
        document.getElementById("ul-id").value = u.id;
        document.getElementById("ul-title").value = u.title;
        document.getElementById("ul-brand").value = u.brand || "";
        document.getElementById("ul-storage").value = u.storage_ram || "";
        document.getElementById("ul-condition").value = u.condition || "Second Mulus";
        document.getElementById("ul-price").value = u.price;
        setSelectValue(document.getElementById("ul-status"), u.status || "Tersedia");
        document.getElementById("ul-photo").value = "";
        document.getElementById("ul-desc").value = u.description || "";
        document.getElementById("ul-edit-label").textContent = `Mode Edit Etalase: ${u.title}`;
        document.getElementById("ul-edit-banner").classList.remove("hidden");
        document.getElementById("ul-form-title").textContent = `Edit Unit Etalase (${u.title})`;
        document.getElementById("ul-submit-btn").textContent = "Simpan Perubahan Unit";
        syncHintUlPrice && syncHintUlPrice();
        window.scrollTo({ top: 0, behavior: "smooth" });
      });
    });

    tbody.querySelectorAll(".del-ul").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const ok = await confirmDialog(
          "Hapus Unit dari Etalase?",
          `Unit "${btn.dataset.label}" akan dihapus dari daftar Jual HP pelanggan.`,
          "Hapus Unit"
        );
        if (!ok) return;
        try {
          const res = await api(`/api/admin/unit-listings/${btn.dataset.id}`, { method: "DELETE" });
          showToast(res.message);
          loadUnitListings();
        } catch (err) {
          showToast(err.message);
        }
      });
    });
  }

  async function loadPortfolio() {
    const { items } = await api("/api/admin/portfolio");
    document.getElementById("admin-portfolio-grid").innerHTML = items
      .map(
        (p) => `
      <article class="portfolio-card">
        <img src="${esc(p.image_url)}" alt="${esc(p.title)}" class="portfolio-img" />
        <div class="portfolio-body">
          <div style="display:flex;gap:6px;flex-wrap:wrap;">
            <span class="badge badge-dark">${esc(p.device_model)}</span>
            <span class="badge">${esc(p.damage_type)}</span>
          </div>
          <div class="portfolio-title">${esc(p.title)}</div>
          <p class="portfolio-desc">${esc(p.description)}</p>
          <button type="button" class="btn btn-outline btn-sm del-port" data-id="${p.id}" data-label="${esc(p.title)}" style="margin-top:auto;">Hapus Dokumentasi</button>
        </div>
      </article>`
      )
      .join("");

    document.querySelectorAll(".del-port").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const ok = await confirmDialog(
          "Hapus Dokumentasi?",
          `Foto dokumentasi "${btn.dataset.label}" akan dihapus dari galeri publik.`,
          "Hapus"
        );
        if (!ok) return;
        try {
          await api(`/api/admin/portfolio/${btn.dataset.id}`, { method: "DELETE" });
          showToast("Dokumentasi dihapus.");
          loadPortfolio();
        } catch (err) {
          showToast(err.message);
        }
      });
    });
  }

  async function loadTrash() {
    const { items, count } = await api("/api/admin/trash");
    document.getElementById("nav-btn-trash").textContent = `10. Riwayat Terhapus (${count})`;
    document.getElementById("tbody-trash").innerHTML = items.length
      ? items
          .map(
            (t) => `
        <tr>
          <td><span class="badge">${esc(t.category_label)}</span></td>
          <td><strong>${esc(t.title)}</strong></td>
          <td>${formatIDR(t.amount)}</td>
          <td style="font-size:11.5px;color:var(--muted);">${esc(t.deleted_at || "-")}</td>
          <td>
            <div class="table-actions">
              <button type="button" class="btn btn-primary btn-xs restore-trash" data-table="${esc(t.table)}" data-id="${t.id}">Pulihkan</button>
              <button type="button" class="btn btn-danger-outline btn-xs purge-trash" data-table="${esc(t.table)}" data-id="${t.id}" data-label="${esc(t.title)}">Hapus Permanen</button>
            </div>
          </td>
        </tr>`
          )
          .join("")
      : '<tr><td colspan="5" style="text-align:center;color:var(--muted);">Tidak ada data di riwayat terhapus.</td></tr>';

    document.querySelectorAll(".restore-trash").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          const res = await api("/api/admin/trash/restore", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ table: btn.dataset.table, id: btn.dataset.id }),
          });
          showToast(res.message);
          refreshAll();
        } catch (err) {
          showToast(err.message);
        }
      });
    });

    document.querySelectorAll(".purge-trash").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const ok = await confirmDialog(
          "Hapus Permanen?",
          `Data "${btn.dataset.label}" akan dihapus permanen dari database dan tidak bisa dikembalikan lagi.`,
          "Hapus Permanen"
        );
        if (!ok) return;
        try {
          const res = await api("/api/admin/trash/purge", {
            method: "DELETE",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ table: btn.dataset.table, id: btn.dataset.id }),
          });
          showToast(res.message);
          loadTrash();
        } catch (err) {
          showToast(err.message);
        }
      });
    });
  }

  // ==================== FORM SUBMISSIONS ====================
  const formToJson = (form) => Object.fromEntries(new FormData(form).entries());

  document.getElementById("form-service").addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = formToJson(e.target);
    const id = payload.id;
    delete payload.id;

    const part = Number(payload.sparepart_cost || 0);
    const price = Number(payload.service_price || 0);
    if (price < part) {
      const proceed = await confirmDialog(
        "Peringatan Selisih Minus",
        `Harga Service (${formatIDR(price)}) lebih kecil dari Modal Sparepart (${formatIDR(part)}). Lanjutkan simpan?`,
        "Ya, Tetap Simpan"
      );
      if (!proceed) return;
    }

    try {
      const url = id ? `/api/admin/services/${id}` : "/api/admin/services";
      const method = id ? "PUT" : "POST";
      const res = await api(url, {
        method,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      resetServiceForm();
      showToast(res.message || "Transaksi service disimpan.");
      refreshAll();
    } catch (err) {
      showToast(err.message);
    }
  });

  document.getElementById("form-unit").addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = formToJson(e.target);
    const id = payload.id;
    delete payload.id;

    const buy = Number(payload.buy_price || 0);
    const sell = Number(payload.sell_price || 0);
    if (payload.status === "Terjual" && sell > 0 && sell < buy) {
      const proceed = await confirmDialog(
        "Peringatan Harga Jual Lebih Rendah",
        `Harga Jual (${formatIDR(sell)}) lebih rendah dari Modal Beli (${formatIDR(buy)}). Yakin ingin simpan?`,
        "Ya, Tetap Simpan"
      );
      if (!proceed) return;
    }

    try {
      const url = id ? `/api/admin/units/${id}` : "/api/admin/units";
      const method = id ? "PUT" : "POST";
      const res = await api(url, {
        method,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      resetUnitForm();
      showToast(res.message || "Transaksi unit disimpan.");
      refreshAll();
    } catch (err) {
      showToast(err.message);
    }
  });

  document.getElementById("form-expense").addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = formToJson(e.target);
    const id = payload.id;
    delete payload.id;
    payload.save_as_preset = document.getElementById("exp-save-preset").checked;
    payload.add_to_sparepart = !id && document.getElementById("exp-add-sparepart").checked;

    try {
      const url = id ? `/api/admin/expenses/${id}` : "/api/admin/expenses";
      const method = id ? "PUT" : "POST";
      const res = await api(url, {
        method,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      resetExpenseForm();
      showToast(res.message || "Pengeluaran dicatat.");
      await loadExpensePresets();
      refreshAll();
    } catch (err) {
      showToast(err.message);
    }
  });

  document.getElementById("form-reserve").addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = formToJson(e.target);
    const id = payload.id;
    delete payload.id;

    try {
      const url = id ? `/api/admin/reserves/${id}` : "/api/admin/reserves";
      const method = id ? "PUT" : "POST";
      const res = await api(url, {
        method,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      resetReserveForm();
      showToast(res.message || "Dana cadangan dialokasikan.");
      refreshAll();
    } catch (err) {
      showToast(err.message);
    }
  });

  document.getElementById("form-sparepart").addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = formToJson(e.target);
    const id = payload.id;
    delete payload.id;

    try {
      const url = id ? `/api/admin/spareparts/${id}` : "/api/admin/spareparts";
      const method = id ? "PUT" : "POST";
      const res = await api(url, {
        method,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      resetSparepartForm();
      showToast(res.message || "Catatan sparepart disimpan.");
      refreshAll();
    } catch (err) {
      showToast(err.message);
    }
  });

  const resetCatalogForm = () => {
    document.getElementById("form-catalog").reset();
    document.getElementById("cat-id").value = "";
    document.getElementById("cat-submit-btn").textContent = "Simpan ke Katalog";
    document.getElementById("cat-cancel-edit").classList.add("hidden");
    syncHintCatPrice && syncHintCatPrice();
  };
  document.getElementById("cat-cancel-edit").addEventListener("click", resetCatalogForm);

  document.getElementById("form-catalog").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const payload = formToJson(e.target);
      const id = payload.id;
      delete payload.id;
      const url = id ? `/api/admin/catalog/${id}` : "/api/admin/catalog";
      const method = id ? "PUT" : "POST";
      const res = await api(url, {
        method,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      resetCatalogForm();
      showToast(res.message || "Katalog diperbarui.");
      loadCatalog();
    } catch (err) {
      showToast(err.message);
    }
  });

  document.getElementById("form-settings").addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = formToJson(e.target);
    payload.show_calculator = document.getElementById("set-show-calc").checked ? "1" : "0";
    payload.show_queue_tracker = document.getElementById("set-show-queue").checked ? "1" : "0";
    payload.show_unit_catalog = document.getElementById("set-show-units").checked ? "1" : "0";
    payload.show_portfolio = document.getElementById("set-show-port").checked ? "1" : "0";
    try {
      const res = await api("/api/admin/settings", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      showToast(res.message);
    } catch (err) {
      showToast(err.message);
    }
  });

  document.getElementById("form-unit-listing").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const id = document.getElementById("ul-id").value;
      const fd = new FormData(e.target);
      fd.delete("id");
      const url = id ? `/api/admin/unit-listings/${id}` : "/api/admin/unit-listings";
      const method = id ? "PUT" : "POST";
      const res = await api(url, {
        method,
        body: fd,
      });
      resetUnitListingForm();
      showToast(res.message || "Etalase Jual HP diperbarui.");
      loadUnitListings();
    } catch (err) {
      showToast(err.message);
    }
  });

  document.getElementById("form-portfolio").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const fd = new FormData(e.target);
      const res = await api("/api/admin/portfolio", {
        method: "POST",
        body: fd,
      });
      e.target.reset();
      showToast(res.message || "Dokumentasi diunggah.");
      loadPortfolio();
    } catch (err) {
      showToast(err.message);
    }
  });

  async function refreshAll() {
    await Promise.all([
      loadReports(),
      loadServices(),
      loadUnits(),
      loadExpensesAndReserves(),
      loadPending(),
      loadCatalog(),
      loadUnitListings(),
      loadPortfolio(),
      loadTrash(),
    ]);
  }

  loadExpensePresets()
    .then(refreshAll)
    .catch((err) => showToast(err.message || "Gagal memuat data dashboard."));
})();
