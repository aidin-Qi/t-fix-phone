(function () {
  const cfg = window.TFIX_CONFIG || {
    brandName: "T-FIX PHONE",
    waAdmin: "6289674104388",
    uncertainNote: "Kerusakan kecil atau tidak pasti disarankan konsultasi langsung via WhatsApp.",
    catalog: []
  };
  const allCatalog = cfg.catalog || [];

  // ==================== NON-BLUR SIDE MENU (MOBILE & DESKTOP) ====================
  const pubSidebar = document.getElementById("pub-sidebar");
  const openBtn = document.getElementById("pub-open-menu");
  const closeBtn = document.getElementById("pub-close-menu");
  const pubBrandClose = document.getElementById("pub-brand-close");

  const openPubMenu = () => {
    if (!pubSidebar) return;
    pubSidebar.classList.add("open");
    document.body.classList.add("side-menu-open");
    openBtn && openBtn.setAttribute("aria-expanded", "true");
  };

  const closePubMenu = () => {
    pubSidebar && pubSidebar.classList.remove("open");
    document.body.classList.remove("side-menu-open");
    openBtn && openBtn.setAttribute("aria-expanded", "false");
  };

  if (openBtn) {
    openBtn.addEventListener("click", () => {
      if (pubSidebar && pubSidebar.classList.contains("open")) {
        closePubMenu();
      } else {
        openPubMenu();
      }
    });
  }
  if (closeBtn) closeBtn.addEventListener("click", closePubMenu);
  if (pubBrandClose) pubBrandClose.addEventListener("click", closePubMenu);

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && pubSidebar && pubSidebar.classList.contains("open")) {
      closePubMenu();
    }
  });

  document.querySelectorAll(".pub-nav-link").forEach((lnk) => {
    lnk.addEventListener("click", () => {
      document.querySelectorAll(".pub-nav-link").forEach((l) => l.classList.remove("active"));
      lnk.classList.add("active");
      if (window.innerWidth < 960) {
        closePubMenu();
      }
    });
  });

  const formatIDR = (num) => {
    const n = Number(num || 0);
    return "Rp" + n.toLocaleString("id-ID");
  };

  const escapeHtml = (str) =>
    String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");

  const buildWaUrl = (device, damage, price, priceType = "pasti") => {
    const msg =
      priceType === "pasti" && Number(price) > 0
        ? `Halo Admin ${cfg.brandName}, saya ingin tanya/booking service HP:\n- Tipe HP: ${device}\n- Kerusakan: ${damage}\n- Harga Pasti Katalog: ${formatIDR(price)}\nApakah antrian sedang tersedia?`
        : `Halo Admin ${cfg.brandName}, saya ingin konsultasi kerusakan HP:\n- Tipe HP: ${device || "(belum dipilih)"}\n- Keluhan: ${damage || "Kerusakan kecil / belum pasti"}\nMohon info estimasi pengecekan & biayanya.`;
    return `https://api.whatsapp.com/send?phone=${encodeURIComponent(cfg.waAdmin)}&text=${encodeURIComponent(msg)}`;
  };

  // ==================== KALKULATOR ESTIMASI (PILIH DAFTAR HP ATAU KETIK HP APA SAJA) ====================
  const calcDeviceSelect = document.getElementById("calc-device-select");
  const calcDeviceCustom = document.getElementById("calc-device-custom");
  const calcDamage = document.getElementById("calc-damage");
  const calcLabel = document.getElementById("calc-label");
  const calcPrice = document.getElementById("calc-price");
  const calcMeta = document.getElementById("calc-meta");
  const calcNote = document.getElementById("calc-note");
  const calcWaBtn = document.getElementById("calc-wa-btn");

  const UNCERTAIN_OPTION = "__KONSULTASI_LAINNYA__";
  const CUSTOM_DEVICE_OPTION = "__HP_LAINNYA__";
  const GENERAL_DAMAGES = [
    "Penggantian LCD / Layar",
    "Ganti Baterai",
    "Tombol / Fleksibel",
    "Speaker / Mic / Papan Cas",
    "Perbaikan Software / Bootloop",
    "HP Mati Total / Kena Air",
  ];

  if (calcDeviceSelect && calcDeviceCustom && calcDamage) {
    const uniqueDevices = [...new Set(allCatalog.map((i) => i.device_model))].sort();
    uniqueDevices.forEach((dev) => {
      const opt = document.createElement("option");
      opt.value = dev;
      opt.textContent = dev;
      calcDeviceSelect.appendChild(opt);
    });
    const otherOpt = document.createElement("option");
    otherOpt.value = CUSTOM_DEVICE_OPTION;
    otherOpt.textContent = "+ HP Lainnya (Ketik Sendiri / Belum Ada di Daftar)";
    calcDeviceSelect.appendChild(otherOpt);

    const findMatchingDevice = (typed) => {
      const q = (typed || "").trim().toLowerCase();
      if (!q) return null;
      const exact = allCatalog.find((i) => i.device_model.toLowerCase() === q);
      return exact ? exact.device_model : null;
    };

    const getActiveDeviceInfo = () => {
      const customVal = (calcDeviceCustom.value || "").trim();
      const selVal = calcDeviceSelect.value;
      if (customVal) {
        const matched = findMatchingDevice(customVal);
        return { rawText: customVal, matchedDevice: matched };
      }
      if (selVal && selVal !== CUSTOM_DEVICE_OPTION) {
        return { rawText: selVal, matchedDevice: selVal };
      }
      return { rawText: "", matchedDevice: null };
    };

    const populateCalcDamages = () => {
      const prevDamage = calcDamage.value;
      const { matchedDevice } = getActiveDeviceInfo();
      calcDamage.innerHTML = '<option value="">-- Pilih Kerusakan --</option>';

      if (matchedDevice) {
        const matches = allCatalog.filter((i) => i.device_model === matchedDevice);
        matches.forEach((m) => {
          const opt = document.createElement("option");
          opt.value = m.damage_type;
          const isFixed = (m.price_type || "pasti") === "pasti" && Number(m.estimated_price) > 0;
          opt.textContent = isFixed
            ? `${m.damage_type} — Harga Pasti ${formatIDR(m.estimated_price)}`
            : `${m.damage_type} — Perlu Cek / Konsultasi WA`;
          calcDamage.appendChild(opt);
        });
        const consultOpt = document.createElement("option");
        consultOpt.value = UNCERTAIN_OPTION;
        consultOpt.textContent = "Kerusakan Kecil / Lainnya (Tombol, Cas, Speaker, Air, Mati Total) → Konsultasi WA";
        calcDamage.appendChild(consultOpt);

        if (prevDamage && [...calcDamage.options].some((o) => o.value === prevDamage)) {
          calcDamage.value = prevDamage;
        } else if (matches.length === 1) {
          calcDamage.value = matches[0].damage_type;
        }
      } else {
        GENERAL_DAMAGES.forEach((dmg) => {
          const opt = document.createElement("option");
          opt.value = dmg;
          opt.textContent = `${dmg} → Konsultasi WA`;
          calcDamage.appendChild(opt);
        });
        const consultOpt = document.createElement("option");
        consultOpt.value = UNCERTAIN_OPTION;
        consultOpt.textContent = "Kerusakan Lainnya → Konsultasi WA";
        calcDamage.appendChild(consultOpt);

        if (prevDamage && [...calcDamage.options].some((o) => o.value === prevDamage)) {
          calcDamage.value = prevDamage;
        }
      }
      updateCalculator();
    };

    const updateCalculator = () => {
      const { rawText: devText, matchedDevice } = getActiveDeviceInfo();
      const dmg = calcDamage.value;

      if (devText && !matchedDevice) {
        const selectedIssue =
          dmg && dmg !== UNCERTAIN_OPTION ? dmg : "Cek kerusakan & ketersediaan sparepart";
        calcLabel.textContent = "Tipe HP Belum Terdaftar di Harga Pasti";
        calcPrice.textContent = "Konsultasi via WA";
        calcMeta.textContent = `Unit "${devText}" belum ada di daftar harga pasti — konsultasi gratis untuk cek harga & stok sparepart.`;
        calcNote.textContent = `Merek/tipe "${devText}" belum tersedia di katalog kami. Klik tombol di kanan untuk langsung konsultasi ke admin via WhatsApp.`;
        calcWaBtn.href = buildWaUrl(devText, selectedIssue, 0, "konsultasi");
        calcWaBtn.textContent = `Konsultasi ${devText} via WA`;
        return;
      }

      if (dmg === UNCERTAIN_OPTION) {
        calcLabel.textContent = "Harga Belum Pasti (Perlu Pengecekan)";
        calcPrice.textContent = "Konsultasi via WA";
        calcMeta.textContent = "Kerusakan kecil/khusus perlu dicek teknisi terlebih dahulu agar estimasi akurat.";
        calcNote.textContent = cfg.uncertainNote;
        calcWaBtn.href = buildWaUrl(matchedDevice || devText, "Kerusakan kecil / tidak ada di daftar pasti", 0, "konsultasi");
        calcWaBtn.textContent = (matchedDevice || devText) ? `Konsultasi ${matchedDevice || devText} via WA` : "Konsultasi Kerusakan via WA";
        return;
      }

      const match = matchedDevice
        ? allCatalog.find((i) => i.device_model === matchedDevice && i.damage_type === dmg)
        : null;

      if (match) {
        const isFixed = (match.price_type || "pasti") === "pasti" && Number(match.estimated_price) > 0;
        if (isFixed) {
          calcLabel.textContent = "Harga Pasti (Termasuk Jasa Pasang)";
          calcPrice.textContent = formatIDR(match.estimated_price);
          calcMeta.textContent = `Estimasi pengerjaan: ${match.estimated_duration} • Harga pasti`;
          calcNote.textContent = match.notes || "Sparepart dipesan presisi sesuai tipe HP.";
          calcWaBtn.href = buildWaUrl(match.device_model, match.damage_type, match.estimated_price, "pasti");
          calcWaBtn.textContent = `Booking ${match.device_model} via WA`;
        } else {
          calcLabel.textContent = "Perlu Cek / Konsultasi Teknisi";
          calcPrice.textContent = "Konsultasi via WA";
          calcMeta.textContent = `Estimasi pengerjaan: ${match.estimated_duration} • Harga ditentukan setelah cek`;
          calcNote.textContent = match.notes || cfg.uncertainNote;
          calcWaBtn.href = buildWaUrl(match.device_model, match.damage_type, 0, "konsultasi");
          calcWaBtn.textContent = `Konsultasi ${match.damage_type} via WA`;
        }
      } else {
        calcLabel.textContent = "Estimasi Biaya";
        calcPrice.textContent = matchedDevice ? "Pilih Kerusakan" : "Pilih / Ketik HP";
        calcMeta.textContent = "Harga pasti tampil otomatis untuk HP yang terdaftar";
        calcNote.textContent =
          "Pilih tipe HP dari daftar yang tersedia untuk melihat harga pasti, atau ketik nama HP apa pun di kolom bawah untuk langsung konsultasi via WhatsApp.";
        calcWaBtn.href = buildWaUrl(devText, "", 0, "konsultasi");
        calcWaBtn.textContent = "Konsultasi / Booking via WA";
      }
    };

    calcDeviceSelect.addEventListener("change", () => {
      if (calcDeviceSelect.value === CUSTOM_DEVICE_OPTION) {
        calcDeviceCustom.focus();
      } else {
        calcDeviceCustom.value = "";
      }
      populateCalcDamages();
    });

    calcDeviceCustom.addEventListener("input", () => {
      const typed = calcDeviceCustom.value.trim();
      if (typed) {
        const matched = findMatchingDevice(typed);
        calcDeviceSelect.value = matched || CUSTOM_DEVICE_OPTION;
      } else if (calcDeviceSelect.value === CUSTOM_DEVICE_OPTION) {
        calcDeviceSelect.value = "";
      }
      populateCalcDamages();
    });

    calcDamage.addEventListener("change", updateCalculator);
    populateCalcDamages();
  }

  // ==================== KATALOG FILTER & SEARCH ====================
  let selectedBrand = "Semua";
  let selectedPriceType = "Semua";
  const priceTypeChips = document.querySelectorAll("#price-type-chips .chip");
  const brandChips = document.querySelectorAll("#brand-chips .chip");
  const searchInput = document.getElementById("catalog-search");
  const damageFilter = document.getElementById("damage-filter");
  const catalogGrid = document.getElementById("catalog-grid");
  const catalogEmpty = document.getElementById("catalog-empty");
  const catalogCount = document.getElementById("catalog-count");

  const renderCatalog = (items) => {
    if (!catalogGrid) return;
    catalogCount.textContent = `${items.length} Layanan Tersedia`;
    if (!items.length) {
      catalogGrid.innerHTML = "";
      const typedQ = (searchInput && searchInput.value ? searchInput.value.trim() : "");
      const emptyTxt = document.getElementById("catalog-empty-text");
      const emptyWa = document.getElementById("catalog-empty-wa");
      if (emptyTxt && emptyWa) {
        if (typedQ) {
          emptyTxt.textContent = `HP atau layanan "${typedQ}" belum tersedia di daftar harga pasti kami.`;
          emptyWa.href = buildWaUrl(typedQ, "Cek estimasi biaya & ketersediaan sparepart", 0, "konsultasi");
          emptyWa.textContent = `Konsultasi ${typedQ} via WhatsApp`;
        } else {
          emptyTxt.textContent = "Tipe HP atau kerusakan yang dicari belum ada di daftar harga pasti.";
          emptyWa.href = buildWaUrl("", "Tanya tipe HP yang belum ada di daftar", 0, "konsultasi");
          emptyWa.textContent = "Konsultasi Langsung via WhatsApp";
        }
      }
      catalogEmpty.classList.remove("hidden");
      return;
    }
    catalogEmpty.classList.add("hidden");
    catalogGrid.innerHTML = items
      .map((item) => {
        const isFixed = (item.price_type || "pasti") === "pasti" && Number(item.estimated_price) > 0;
        return `
      <article class="catalog-card">
        <div>
          <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
            <span class="badge badge-dark">${escapeHtml(item.brand)}</span>
            <span class="badge ${isFixed ? "" : "badge-outline"}">${isFixed ? "Harga Pasti" : "Konsultasi WA"}</span>
          </div>
          <h3 class="catalog-device">${escapeHtml(item.device_model)}</h3>
          <div class="catalog-damage">${escapeHtml(item.damage_type)}</div>
          <p class="catalog-notes">${escapeHtml(item.notes || (isFixed ? "Sudah termasuk jasa pemasangan rapi & pengecekan fungsi." : "Harga menyesuaikan kondisi komponen setelah pengecekan."))}</p>
        </div>
        <div>
          <div class="catalog-price-row">
            <div>
              <div style="font-size:11px;color:var(--muted);font-weight:700;text-transform:uppercase;">${isFixed ? "Harga Pasti" : "Estimasi"}</div>
              <div class="price-tag">${isFixed ? formatIDR(item.estimated_price) : "Cek via WA"}</div>
            </div>
            <div class="duration-tag">Est. ${escapeHtml(item.estimated_duration)}</div>
          </div>
          <a href="${buildWaUrl(item.device_model, item.damage_type, item.estimated_price, isFixed ? "pasti" : "konsultasi")}"
             target="_blank" rel="noopener"
             class="btn ${isFixed ? "btn-primary" : "btn-outline"} btn-block" style="margin-top:12px;">
            ${isFixed ? "Booking via WA" : "Konsultasi Kerusakan via WA"}
          </a>
        </div>
      </article>`;
      })
      .join("");
  };

  let fetchTimer = null;
  const fetchCatalog = async () => {
    if (!catalogGrid) return;
    const params = new URLSearchParams({
      brand: selectedBrand,
      price_type: selectedPriceType === "Semua" ? "" : selectedPriceType,
      damage: damageFilter.value,
      q: searchInput.value.trim(),
    });
    try {
      const res = await fetch(`/api/public/catalog?${params.toString()}`);
      const data = await res.json();
      renderCatalog(data.items || []);
    } catch {
      renderCatalog(allCatalog);
    }
  };

  priceTypeChips.forEach((chip) => {
    chip.addEventListener("click", () => {
      priceTypeChips.forEach((c) => c.classList.remove("active"));
      chip.classList.add("active");
      selectedPriceType = chip.dataset.pricetype;
      fetchCatalog();
    });
  });

  brandChips.forEach((chip) => {
    chip.addEventListener("click", () => {
      brandChips.forEach((c) => c.classList.remove("active"));
      chip.classList.add("active");
      selectedBrand = chip.dataset.brand;
      fetchCatalog();
    });
  });

  if (damageFilter) damageFilter.addEventListener("change", fetchCatalog);
  if (searchInput) {
    searchInput.addEventListener("input", () => {
      clearTimeout(fetchTimer);
      fetchTimer = setTimeout(fetchCatalog, 180);
    });
  }

  renderCatalog(allCatalog);

  // ==================== CEK STATUS ANTRIAN ====================
  const trackForm = document.getElementById("track-form");
  const trackInput = document.getElementById("track-input");
  const trackResults = document.getElementById("track-results");

  const STEPS = [
    "Menunggu Antrian",
    "Menunggu Sparepart",
    "Proses Pengerjaan",
    "Selesai & Siap Diambil",
  ];

  const getStepIndex = (status) => {
    const idx = STEPS.indexOf(status);
    return idx >= 0 ? idx : 0;
  };

  const performTrack = async (query) => {
    if (!query || !trackResults) return;
    trackResults.innerHTML = '<p style="margin-top:14px;color:var(--muted);">Mencari data antrian...</p>';
    try {
      const res = await fetch(`/api/public/track?q=${encodeURIComponent(query)}`);
      const data = await res.json();
      const rows = data.results || [];
      if (!rows.length) {
        trackResults.innerHTML = `
          <div class="track-result-item">
            <p style="font-weight:800;">Nomor antrian "${escapeHtml(query)}" tidak ditemukan.</p>
            <p style="font-size:13px;color:var(--muted);margin-top:4px;">Pastikan Anda memasukkan Nomor Antrian yang persis diberikan oleh admin (contoh format: TFX-2612-001-XXXX), atau hubungi admin via WhatsApp.</p>
          </div>`;
        return;
      }

      trackResults.innerHTML = rows
        .map((r) => {
          const curIdx = getStepIndex(r.queue_status);
          const stepsHtml = STEPS.map((st, idx) => {
            let cls = "step-node";
            if (idx < curIdx) cls += " done";
            if (idx === curIdx) cls += " current";
            return `<div class="${cls}">${idx + 1}. ${st}</div>`;
          }).join("");

          const waAsk = `https://api.whatsapp.com/send?phone=${encodeURIComponent(cfg.waAdmin)}&text=${encodeURIComponent(
            `Halo Admin ${cfg.brandName}, saya ingin menanyakan update antrian ${r.queue_code} (${r.device_model}).`
          )}`;

          return `
          <div class="track-result-item">
            <div style="display:flex;flex-wrap:wrap;justify-content:space-between;gap:10px;align-items:center;">
              <div>
                <span class="badge badge-dark">${escapeHtml(r.queue_code)}</span>
                <span class="badge" style="margin-left:6px;">${escapeHtml(r.transaction_date)}</span>
              </div>
              <span class="badge ${r.payment_status === "Lunas" ? "badge-dark" : "badge-outline"}">
                Pembayaran: ${escapeHtml(r.payment_status)}
              </span>
            </div>

            <div style="margin-top:10px;">
              <div style="font-size:18px;font-weight:900;">${escapeHtml(r.device_model)} &mdash; ${escapeHtml(r.damage_type)}</div>
              <div style="font-size:13px;color:var(--muted);">Atas nama: <strong>${escapeHtml(r.customer_display)}</strong> &bull; Total Biaya: <strong>${formatIDR(r.service_price)}</strong>${r.remaining_due > 0 ? ` &bull; Sisa Belum Lunas: <strong>${formatIDR(r.remaining_due)}</strong>` : ""}</div>
            </div>

            <div class="stepper">${stepsHtml}</div>

            <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;">
              <div style="font-size:12.5px;color:var(--muted);">${escapeHtml(r.notes || "Pantau halaman ini secara berkala untuk update pengerjaan.")}</div>
              <a href="${waAsk}" target="_blank" rel="noopener" class="btn btn-primary btn-sm">Tanya Teknisi via WA</a>
            </div>
          </div>`;
        })
        .join("");
    } catch {
      trackResults.innerHTML = '<p style="margin-top:14px;color:var(--ink);">Terjadi kesalahan saat memeriksa status antrian.</p>';
    }
  };

  if (trackForm) {
    trackForm.addEventListener("submit", (e) => {
      e.preventDefault();
      performTrack(trackInput.value.trim());
    });
  }

  document.querySelectorAll(".sample-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (!trackInput) return;
      trackInput.value = btn.dataset.code;
      performTrack(btn.dataset.code);
    });
  });

  // ==================== ETALASE JUAL HP & INTERACTIVE PHOTO ZOOM ====================
  const unitSaleGrid = document.getElementById("unit-sale-grid");
  const unitSaleEmpty = document.getElementById("unit-sale-empty");
  const unitFilterChips = document.querySelectorAll("#unit-sale-filters .chip");
  const allUnitListings = cfg.unitListings || [];
  let selectedUnitStatus = "Semua";

  const zoomModal = document.getElementById("photo-zoom-modal");
  const zoomImg = document.getElementById("zoom-img");
  const zoomViewport = document.getElementById("zoom-viewport");
  const zoomTitle = document.getElementById("zoom-title");
  const zoomSubtitle = document.getElementById("zoom-subtitle");
  const zoomLevelLabel = document.getElementById("zoom-level-label");
  const zoomInBtn = document.getElementById("zoom-in-btn");
  const zoomOutBtn = document.getElementById("zoom-out-btn");
  const zoomResetBtn = document.getElementById("zoom-reset-btn");
  const zoomCloseBtn = document.getElementById("zoom-close-btn");

  let zoomScale = 1;
  let panX = 0;
  let panY = 0;
  let isDragging = false;
  let dragStartX = 0;
  let dragStartY = 0;

  const applyZoomTransform = () => {
    if (!zoomImg || !zoomLevelLabel) return;
    if (zoomScale <= 1) {
      zoomScale = 1;
      panX = 0;
      panY = 0;
    }
    zoomImg.style.transform = `translate(${panX}px, ${panY}px) scale(${zoomScale})`;
    zoomImg.classList.toggle("is-zoomed", zoomScale > 1);
    zoomLevelLabel.textContent = `${Math.round(zoomScale * 100)}%`;
  };

  const setZoom = (nextScale) => {
    const prevScale = zoomScale;
    zoomScale = Math.min(4, Math.max(1, Number(nextScale) || 1));
    if (zoomScale > 1 && prevScale > 1) {
      const ratio = (zoomScale - 1) / (prevScale - 1);
      if (zoomScale < prevScale) {
        panX *= ratio;
        panY *= ratio;
      }
    }
    applyZoomTransform();
  };

  const openZoomModal = (src, title, subtitle) => {
    if (!zoomModal || !zoomImg || !src) return;
    zoomImg.src = src;
    zoomImg.alt = title || "Foto Unit HP";
    if (zoomTitle) zoomTitle.textContent = title || "Foto Unit HP";
    if (zoomSubtitle) zoomSubtitle.textContent = subtitle || "Gunakan tombol +/- atau scroll mouse untuk zoom in / zoom out";
    zoomScale = 1;
    panX = 0;
    panY = 0;
    applyZoomTransform();
    zoomModal.classList.remove("hidden");
  };

  const closeZoomModal = () => {
    if (!zoomModal) return;
    zoomModal.classList.add("hidden");
    isDragging = false;
    zoomImg && zoomImg.classList.remove("is-dragging");
  };

  if (zoomInBtn) zoomInBtn.addEventListener("click", () => setZoom(zoomScale + 0.4));
  if (zoomOutBtn) zoomOutBtn.addEventListener("click", () => setZoom(zoomScale - 0.4));
  if (zoomResetBtn) zoomResetBtn.addEventListener("click", () => setZoom(1));
  if (zoomCloseBtn) zoomCloseBtn.addEventListener("click", closeZoomModal);

  if (zoomViewport && zoomImg) {
    zoomViewport.addEventListener("click", (e) => {
      if (e.target === zoomViewport) closeZoomModal();
    });

    zoomViewport.addEventListener(
      "wheel",
      (e) => {
        e.preventDefault();
        const delta = e.deltaY < 0 ? 0.25 : -0.25;
        setZoom(zoomScale + delta);
      },
      { passive: false }
    );

    zoomImg.addEventListener("dblclick", () => {
      setZoom(zoomScale > 1.1 ? 1 : 2.2);
    });

    zoomImg.addEventListener("pointerdown", (e) => {
      if (zoomScale <= 1) return;
      isDragging = true;
      dragStartX = e.clientX - panX;
      dragStartY = e.clientY - panY;
      zoomImg.classList.add("is-dragging");
      zoomImg.setPointerCapture(e.pointerId);
    });

    zoomImg.addEventListener("pointermove", (e) => {
      if (!isDragging) return;
      panX = e.clientX - dragStartX;
      panY = e.clientY - dragStartY;
      applyZoomTransform();
    });

    const stopDrag = () => {
      isDragging = false;
      zoomImg.classList.remove("is-dragging");
    };
    zoomImg.addEventListener("pointerup", stopDrag);
    zoomImg.addEventListener("pointercancel", stopDrag);
  }

  document.addEventListener("keydown", (e) => {
    if (!zoomModal || zoomModal.classList.contains("hidden")) return;
    if (e.key === "Escape") closeZoomModal();
    if (e.key === "+" || e.key === "=") setZoom(zoomScale + 0.4);
    if (e.key === "-") setZoom(zoomScale - 0.4);
  });

  // Izinkan zoom foto portofolio juga
  document.querySelectorAll(".portfolio-img").forEach((img) => {
    img.style.cursor = "zoom-in";
    img.addEventListener("click", () => {
      openZoomModal(img.src, img.alt || "Dokumentasi Service", "Foto Hasil Service T-FIX PHONE");
    });
  });

  const renderUnitListings = (items) => {
    if (!unitSaleGrid || !unitSaleEmpty) return;
    const filtered =
      selectedUnitStatus === "Semua"
        ? items
        : items.filter((u) => u.status === selectedUnitStatus);

    if (!filtered.length) {
      unitSaleGrid.innerHTML = "";
      unitSaleEmpty.classList.remove("hidden");
      return;
    }

    unitSaleEmpty.classList.add("hidden");
    unitSaleGrid.innerHTML = filtered
      .map((u) => {
        const isSold = u.status === "Laku";
        const waMsg = isSold
          ? `Halo Admin ${cfg.brandName}, saya melihat unit ${u.title} sudah laku. Apakah ada unit sejenis yang tersedia?`
          : `Halo Admin ${cfg.brandName}, saya berminat membeli unit HP:\n- Unit: ${u.title}\n- Harga: ${formatIDR(u.price)}\nApakah unit ini masih tersedia?`;
        const waHref = `https://api.whatsapp.com/send?phone=${encodeURIComponent(cfg.waAdmin)}&text=${encodeURIComponent(waMsg)}`;
        const subtitle = `${u.brand ? u.brand + " • " : ""}${formatIDR(u.price)} • ${isSold ? "Sudah Laku" : "Tersedia"}`;
        return `
      <article class="unit-sale-card ${isSold ? "is-sold" : ""}">
        <div class="unit-photo-wrap js-zoom-trigger" data-src="${escapeHtml(u.image_url)}" data-title="${escapeHtml(u.title)}" data-sub="${escapeHtml(subtitle)}">
          <img src="${escapeHtml(u.image_url)}" alt="${escapeHtml(u.title)}" class="unit-photo-img" loading="lazy" />
          <span class="${isSold ? "sold-overlay-badge" : "avail-overlay-badge"}">${isSold ? "Sudah Laku" : "Tersedia"}</span>
          <span class="zoom-hint-pill">Klik untuk Zoom</span>
        </div>
        <div class="unit-sale-body">
          <div class="unit-sale-specs">
            ${u.brand ? `<span class="badge badge-dark">${escapeHtml(u.brand)}</span>` : ""}
            ${u.storage_ram ? `<span class="badge">${escapeHtml(u.storage_ram)}</span>` : ""}
            ${u.condition ? `<span class="badge badge-outline">${escapeHtml(u.condition)}</span>` : ""}
          </div>
          <h3 class="unit-sale-title">${escapeHtml(u.title)}</h3>
          ${u.description ? `<p class="unit-sale-desc">${escapeHtml(u.description)}</p>` : ""}
          <div class="unit-sale-footer">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
              <div>
                <div style="font-size:11px;color:var(--muted);font-weight:700;text-transform:uppercase;">${isSold ? "Status: Terjual" : "Harga Unit"}</div>
                <div class="price-tag">${formatIDR(u.price)}</div>
              </div>
              <button type="button" class="btn btn-outline btn-xs js-zoom-trigger" data-src="${escapeHtml(u.image_url)}" data-title="${escapeHtml(u.title)}" data-sub="${escapeHtml(subtitle)}">
                Zoom Foto
              </button>
            </div>
            <a href="${waHref}" target="_blank" rel="noopener" class="btn ${isSold ? "btn-outline" : "btn-primary"} btn-block btn-sm">
              ${isSold ? "Sudah Laku — Tanya Unit Lain" : "Beli / Tanya via WA"}
            </a>
          </div>
        </div>
      </article>`;
      })
      .join("");

    unitSaleGrid.querySelectorAll(".js-zoom-trigger").forEach((el) => {
      el.addEventListener("click", () => {
        openZoomModal(el.dataset.src, el.dataset.title, el.dataset.sub);
      });
    });
  };

  unitFilterChips.forEach((chip) => {
    chip.addEventListener("click", () => {
      unitFilterChips.forEach((c) => c.classList.remove("active"));
      chip.classList.add("active");
      selectedUnitStatus = chip.dataset.ustatus;
      renderUnitListings(allUnitListings);
    });
  });

  if (unitSaleGrid) {
    renderUnitListings(allUnitListings);
  }
})();
