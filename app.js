const API_BASE = '';
let currentProducts = [];
let editingProductId = null;

document.addEventListener('DOMContentLoaded', () => {
    initTabs();
    loadAllData();
});

function initTabs() {
    document.querySelectorAll('.tab').forEach(tab => {
        tab.addEventListener('click', () => {
            const tabName = tab.dataset.tab;
            switchTab(tabName);
        });
    });
}

function switchTab(tabName) {
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    document.querySelectorAll('.panel').forEach(p => p.classList.remove('active'));
    document.querySelector(`.tab[data-tab="${tabName}"]`).classList.add('active');
    document.getElementById(`panel-${tabName}`).classList.add('active');

    if (tabName === 'lowstock') loadLowStock();
    if (tabName === 'stats') loadStats();
}

async function api(url, method = 'GET', body = null) {
    const options = {
        method,
        headers: { 'Content-Type': 'application/json' }
    };
    if (body) options.body = JSON.stringify(body);
    const res = await fetch(API_BASE + url, options);
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || '请求失败');
    return data;
}

function showMessage(text, type = 'success') {
    const el = document.getElementById('message');
    el.innerHTML = `<div class="alert alert-${type}">${text}</div>`;
    setTimeout(() => (el.innerHTML = ''), 3000);
}

function yuanToFen(yuanStr) {
    const yuan = parseFloat(yuanStr);
    if (isNaN(yuan)) return 0;
    return Math.round(yuan * 100);
}

function fenToYuan(fen) {
    return (fen / 100).toFixed(2);
}

function loadAllData() {
    loadProducts();
    loadSales();
}

async function loadProducts() {
    try {
        currentProducts = await api('/api/products');
        renderProductList();
        renderProductSelects();
    } catch (e) {
        showMessage(e.message, 'error');
    }
}

function renderProductList() {
    const tbody = document.getElementById('product-list');
    if (currentProducts.length === 0) {
        tbody.innerHTML = '<tr><td colspan="7" class="empty">暂无商品，点击上方添加</td></tr>';
        return;
    }
    tbody.innerHTML = currentProducts.map(p => `
        <tr>
            <td>${p.id}</td>
            <td>${p.name}</td>
            <td><span class="badge badge-${p.difficulty}">${p.difficulty}</span></td>
            <td>${p.pieces} 片</td>
            <td class="price">¥${fenToYuan(p.price)}</td>
            <td>
                <span class="badge ${p.stock < 5 ? 'badge-low' : 'badge-ok'}">
                    ${p.stock} 件
                </span>
            </td>
            <td>
                <div class="actions">
                    <button class="btn btn-warning btn-sm" onclick="openEditModal(${p.id})">编辑</button>
                    <button class="btn btn-danger btn-sm" onclick="deleteProduct(${p.id})">删除</button>
                    <button class="btn btn-primary btn-sm" onclick="viewProductHistory(${p.id})">销售历史</button>
                </div>
            </td>
        </tr>
    `).join('');
}

function renderProductSelects() {
    const options = currentProducts.map(p => `<option value="${p.id}" data-price="${p.price}" data-stock="${p.stock}">${p.name} (库存: ${p.stock})</option>`).join('');
    document.getElementById('sale-product').innerHTML = options || '<option value="">暂无商品</option>';
    document.getElementById('history-product').innerHTML = options || '<option value="">暂无商品</option>';
}

async function addProduct() {
    const name = document.getElementById('product-name').value.trim();
    const difficulty = document.getElementById('product-difficulty').value;
    const pieces = parseInt(document.getElementById('product-pieces').value);
    const price = yuanToFen(document.getElementById('product-price-yuan').value);
    const stock = parseInt(document.getElementById('product-stock').value) || 0;

    if (!name) {
        showMessage('请输入商品名', 'error');
        return;
    }
    if (!pieces || pieces <= 0) {
        showMessage('请输入有效的片数', 'error');
        return;
    }

    try {
        await api('/api/products', 'POST', { name, difficulty, pieces, price, stock });
        showMessage('商品添加成功');
        document.getElementById('product-name').value = '';
        document.getElementById('product-pieces').value = '';
        document.getElementById('product-price-yuan').value = '';
        document.getElementById('product-stock').value = '';
        loadProducts();
    } catch (e) {
        showMessage(e.message, 'error');
    }
}

function openEditModal(productId) {
    const product = currentProducts.find(p => p.id === productId);
    if (!product) return;

    editingProductId = productId;
    document.getElementById('edit-name').value = product.name;
    document.getElementById('edit-difficulty').value = product.difficulty;
    document.getElementById('edit-pieces').value = product.pieces;
    document.getElementById('edit-price-yuan').value = fenToYuan(product.price);
    document.getElementById('edit-stock').value = product.stock;
    document.getElementById('edit-modal').classList.add('active');
}

function closeEditModal() {
    editingProductId = null;
    document.getElementById('edit-modal').classList.remove('active');
}

async function saveEdit() {
    if (!editingProductId) return;

    const name = document.getElementById('edit-name').value.trim();
    const difficulty = document.getElementById('edit-difficulty').value;
    const pieces = parseInt(document.getElementById('edit-pieces').value);
    const price = yuanToFen(document.getElementById('edit-price-yuan').value);
    const stock = parseInt(document.getElementById('edit-stock').value);

    const data = {};
    if (name) data.name = name;
    if (difficulty) data.difficulty = difficulty;
    if (pieces) data.pieces = pieces;
    if (!isNaN(price)) data.price = price;
    if (!isNaN(stock)) data.stock = stock;

    try {
        await api(`/api/products/${editingProductId}`, 'PUT', data);
        showMessage('商品更新成功');
        closeEditModal();
        loadProducts();
    } catch (e) {
        showMessage(e.message, 'error');
    }
}

async function deleteProduct(productId) {
    if (!confirm('确定要删除这个商品吗？有销售记录的商品无法删除。')) return;
    try {
        await api(`/api/products/${productId}`, 'DELETE');
        showMessage('商品删除成功');
        loadProducts();
    } catch (e) {
        showMessage(e.message, 'error');
    }
}

async function loadSales() {
    try {
        const sales = await api('/api/sales');
        renderSalesList(sales);
    } catch (e) {
        showMessage(e.message, 'error');
    }
}

function renderSalesList(sales) {
    const tbody = document.getElementById('sales-list');
    if (sales.length === 0) {
        tbody.innerHTML = '<tr><td colspan="7" class="empty">暂无销售记录</td></tr>';
        return;
    }
    tbody.innerHTML = sales.map(s => `
        <tr>
            <td>${s.id}</td>
            <td>${s.product_name}</td>
            <td>${s.quantity}</td>
            <td class="price">¥${fenToYuan(s.unit_price)}</td>
            <td class="price">¥${fenToYuan(s.quantity * s.unit_price)}</td>
            <td>${s.buyer_phone || '-'}</td>
            <td>${s.sale_time}</td>
        </tr>
    `).join('');
}

async function createSale() {
    const productId = parseInt(document.getElementById('sale-product').value);
    const quantity = parseInt(document.getElementById('sale-quantity').value);
    const unitPrice = yuanToFen(document.getElementById('sale-price-yuan').value);
    const buyerPhone = document.getElementById('sale-phone').value.trim();

    if (!productId) {
        showMessage('请选择商品', 'error');
        return;
    }
    if (!quantity || quantity <= 0) {
        showMessage('请输入有效的销售数量', 'error');
        return;
    }
    if (isNaN(unitPrice) || unitPrice < 0) {
        showMessage('请输入有效的售价', 'error');
        return;
    }

    try {
        await api('/api/sales', 'POST', {
            product_id: productId,
            quantity,
            unit_price: unitPrice,
            buyer_phone: buyerPhone
        });
        showMessage('销售成功，库存已扣减');
        document.getElementById('sale-quantity').value = '1';
        document.getElementById('sale-price-yuan').value = '';
        document.getElementById('sale-phone').value = '';
        loadAllData();
    } catch (e) {
        showMessage(e.message, 'error');
    }
}

async function loadLowStock() {
    try {
        const products = await api('/api/products/low-stock');
        const container = document.getElementById('lowstock-list');
        if (products.length === 0) {
            container.innerHTML = '<div class="empty">🎉 所有商品库存充足（均≥5件）</div>';
            return;
        }
        container.innerHTML = `
            <table>
                <thead>
                    <tr>
                        <th>ID</th>
                        <th>商品名</th>
                        <th>难度</th>
                        <th>片数</th>
                        <th>价格</th>
                        <th>当前库存</th>
                    </tr>
                </thead>
                <tbody>
                    ${products.map(p => `
                        <tr>
                            <td>${p.id}</td>
                            <td>${p.name}</td>
                            <td><span class="badge badge-${p.difficulty}">${p.difficulty}</span></td>
                            <td>${p.pieces} 片</td>
                            <td class="price">¥${fenToYuan(p.price)}</td>
                            <td><span class="badge badge-low">${p.stock} 件</span></td>
                        </tr>
                    `).join('')}
                </tbody>
            </table>
        `;
    } catch (e) {
        showMessage(e.message, 'error');
    }
}

async function loadStats() {
    try {
        const stats = await api('/api/sales/stats/monthly');
        document.getElementById('stats-month').textContent = stats.month;
        document.getElementById('stats-count').textContent = stats.sale_count;
        document.getElementById('stats-quantity').textContent = stats.total_quantity;
        document.getElementById('stats-amount').textContent = '¥' + fenToYuan(stats.total_amount);
    } catch (e) {
        showMessage(e.message, 'error');
    }
}

async function showProductHistory() {
    const productId = parseInt(document.getElementById('history-product').value);
    if (!productId) {
        showMessage('请选择商品', 'error');
        return;
    }
    await viewProductHistory(productId);
}

async function viewProductHistory(productId) {
    try {
        const history = await api(`/api/products/sales-history?product_id=${productId}`);
        const container = document.getElementById('product-history');
        switchTab('stats');

        if (history.sales.length === 0) {
            container.innerHTML = `<div class="empty" style="margin-top: 20px;">${history.product.name} 暂无销售记录</div>`;
            return;
        }

        const totalQty = history.sales.reduce((sum, s) => sum + s.quantity, 0);
        const totalAmt = history.sales.reduce((sum, s) => sum + s.quantity * s.unit_price, 0);

        container.innerHTML = `
            <div style="margin-top: 20px; padding: 15px; background: #f8f9fa; border-radius: 8px; margin-bottom: 15px;">
                <strong>${history.product.name}</strong>
                <span style="margin-left: 20px; color: #666;">累计销售：${totalQty} 件</span>
                <span style="margin-left: 20px; color: #e53e3e; font-weight: 600;">累计销售额：¥${fenToYuan(totalAmt)}</span>
            </div>
            <table>
                <thead>
                    <tr>
                        <th>ID</th>
                        <th>数量</th>
                        <th>单价</th>
                        <th>小计</th>
                        <th>购买者</th>
                        <th>时间</th>
                    </tr>
                </thead>
                <tbody>
                    ${history.sales.map(s => `
                        <tr>
                            <td>${s.id}</td>
                            <td>${s.quantity}</td>
                            <td class="price">¥${fenToYuan(s.unit_price)}</td>
                            <td class="price">¥${fenToYuan(s.quantity * s.unit_price)}</td>
                            <td>${s.buyer_phone || '-'}</td>
                            <td>${s.sale_time}</td>
                        </tr>
                    `).join('')}
                </tbody>
            </table>
        `;
    } catch (e) {
        showMessage(e.message, 'error');
    }
}
