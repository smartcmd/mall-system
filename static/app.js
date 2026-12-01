let currentCaptchaId = "";
let currentCaptchaCode = "";
let authToken = "";
let currentUser = null;

function showAlert(elId, msg, isError = true) {
  const el = document.getElementById(elId);
  el.textContent = msg;
  el.className = "alert " + (isError ? "error" : "success");
  el.style.display = "block";
}

function hideAlert(elId) {
  const el = document.getElementById(elId);
  el.style.display = "none";
}

async function refreshCaptcha() {
  const res = await fetch("/api/captcha");
  const data = await res.json();
  currentCaptchaId = data.captcha_id;
  currentCaptchaCode = data.debug_hint;
  const box = document.getElementById("captchaImg");
  box.innerHTML = data.svg;
  box.dataset.code = data.debug_hint;
}

document.getElementById("captchaImg").addEventListener("click", refreshCaptcha);

document.getElementById("loginForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  hideAlert("loginMsg");

  const username = document.getElementById("username").value;
  const password = document.getElementById("password").value;
  const captchaCode = document.getElementById("captcha").value;

  const res = await fetch("/api/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      username,
      password,
      captcha_id: currentCaptchaId,
      captcha_code: captchaCode,
    }),
  });
  const data = await res.json();
  if (!res.ok || !data.ok) {
    showAlert("loginMsg", data.message || "登录失败", true);
    // 密码错误时清空密码框；故意保留轻微缺陷：用户名不存在时未清空用户名框
    if ((data.message || "").includes("密码错误")) {
      document.getElementById("password").value = "";
    }
    return;
  }

  authToken = data.user.token;
  currentUser = data.user;
  document.getElementById("loginView").style.display = "none";
  document.getElementById("appView").style.display = "block";
  document.getElementById("userArea").style.display = "flex";
  document.getElementById("welcomeText").textContent =
    `欢迎，${currentUser.display_name}（${currentUser.username}）`;
  document.getElementById("adminPanel").style.display =
    currentUser.role === "admin" ? "block" : "none";

  await loadDashboardData();
});

document.getElementById("logoutBtn").addEventListener("click", async () => {
  await fetch("/api/auth/logout", {
    method: "POST",
    headers: { "X-Token": authToken },
  });
  authToken = "";
  currentUser = null;
  document.getElementById("appView").style.display = "none";
  document.getElementById("userArea").style.display = "none";
  document.getElementById("loginView").style.display = "flex";
  document.getElementById("password").value = "";
  document.getElementById("captcha").value = "";
  hideAlert("loginMsg");
  await refreshCaptcha();
});

async function loadDashboardData() {
  const [prodRes, tplRes, myCpnRes, ordRes] = await Promise.all([
    fetch("/api/products"),
    fetch("/api/coupons/templates"),
    fetch("/api/coupons/my", { headers: { "X-Token": authToken } }),
    fetch("/api/orders/my", { headers: { "X-Token": authToken } }),
  ]);

  const prodData = await prodRes.json();
  const prodSel = document.getElementById("productSelect");
  prodSel.innerHTML = prodData.items
    .map(
      (p) =>
        `<option value="${p.id}">${p.id} ${p.name} — ¥${p.price.toFixed(2)}（库存 ${p.stock}）</option>`
    )
    .join("");

  const myCpnData = await myCpnRes.json();
  const cpnSel = document.getElementById("couponSelect");
  cpnSel.innerHTML =
    `<option value="">不使用优惠券</option>` +
    myCpnData.items
      .map(
        (c) =>
          `<option value="${c.user_coupon_id}">[${c.user_coupon_id}] ${c.name}（状态:${c.status}，有效期至:${c.expire_date}）</option>`
      )
      .join("");

  const tplData = await tplRes.json();
  const tplList = document.getElementById("templateList");
  tplList.innerHTML = tplData.items
    .map(
      (t) => `
      <div class="coupon-item">
        <div>
          <div class="coupon-name">${t.name}</div>
          <div class="coupon-meta">编号：${t.id} | 满 ¥${t.min_spend} 可用 | 剩余 ${t.total_quota - t.claimed_count}/${t.total_quota} | 截止 ${t.expire_date}</div>
        </div>
        <button class="btn btn-outline" onclick="claimCoupon('${t.id}')">领取</button>
      </div>`
    )
    .join("");

  const ordData = await ordRes.json();
  const tbody = document.getElementById("orderTableBody");
  if (!ordData.items.length) {
    tbody.innerHTML = `<tr><td colspan="7" class="empty-cell">暂无订单记录</td></tr>`;
  } else {
    tbody.innerHTML = ordData.items
      .map(
        (o) => `
        <tr>
          <td>${o.id}</td>
          <td>${o.product_name}</td>
          <td>${o.quantity}</td>
          <td>¥${o.original_amount.toFixed(2)}</td>
          <td class="discount-text">-¥${o.discount_amount.toFixed(2)}</td>
          <td><strong>¥${o.final_amount.toFixed(2)}</strong></td>
          <td>${o.created_at}</td>
        </tr>`
      )
      .join("");
  }
}

window.claimCoupon = async function (templateId) {
  hideAlert("claimMsg");
  const res = await fetch("/api/coupons/claim", {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Token": authToken },
    body: JSON.stringify({ template_id: templateId }),
  });
  const data = await res.json();
  showAlert("claimMsg", data.message, !res.ok || !data.ok);
  if (res.ok && data.ok) {
    await loadDashboardData();
  }
};

async function handleCheckout(commit) {
  hideAlert("checkoutMsg");
  const product_id = document.getElementById("productSelect").value;
  const quantity = document.getElementById("quantityInput").value;
  const user_coupon_id = document.getElementById("couponSelect").value || null;
  const url = commit ? "/api/orders" : "/api/orders/preview";
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Token": authToken },
    body: JSON.stringify({ product_id, quantity, user_coupon_id }),
  });
  const data = await res.json();
  if (!res.ok || !data.ok) {
    document.getElementById("summaryBox").style.display = "none";
    showAlert("checkoutMsg", data.message || "结算失败", true);
    return;
  }
  showAlert("checkoutMsg", data.message, false);
  const d = data.data;
  document.getElementById("sumOrig").textContent = `¥${d.original_amount.toFixed(2)}`;
  document.getElementById("sumDisc").textContent = `-¥${d.discount_amount.toFixed(2)}`;
  document.getElementById("sumFinal").textContent = `¥${d.final_amount.toFixed(2)}`;
  document.getElementById("summaryBox").style.display = "block";
  if (commit) {
    await loadDashboardData();
  }
}

document.getElementById("previewBtn").addEventListener("click", () => handleCheckout(false));
document.getElementById("submitOrderBtn").addEventListener("click", () => handleCheckout(true));

document.getElementById("createCouponBtn").addEventListener("click", async () => {
  hideAlert("adminMsg");
  const payload = {
    id: document.getElementById("admId").value,
    name: document.getElementById("admName").value,
    coupon_type: document.getElementById("admType").value,
    min_spend: document.getElementById("admMin").value,
    discount_value: document.getElementById("admVal").value,
    max_discount: document.getElementById("admVal").value,
    total_quota: document.getElementById("admQuota").value,
    expire_date: "2027-12-31",
  };
  const res = await fetch("/api/admin/coupons", {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Token": authToken },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  showAlert("adminMsg", data.message, !res.ok || !data.ok);
  if (res.ok && data.ok) {
    await loadDashboardData();
  }
});

refreshCaptcha();
