/**
 * CertVerify AI — Frontend Application Logic
 */

const API_BASE = window.location.origin;
let selectedFile = null;

// ===== DOM Elements =====
const uploadZone = document.getElementById('upload-zone');
const fileInput = document.getElementById('file-input');
const filePreview = document.getElementById('file-preview');
const fileName = document.getElementById('file-name');
const fileSize = document.getElementById('file-size');
const fileRemove = document.getElementById('file-remove');
const btnVerify = document.getElementById('btn-verify');
const uploadContainer = document.getElementById('upload-container');
const loadingContainer = document.getElementById('loading-container');
const resultsContainer = document.getElementById('results-container');
const btnNewVerify = document.getElementById('btn-new-verify');

// ===== Navigation =====
document.querySelectorAll('.nav-btn').forEach(btn => {
    btn.addEventListener('click', () => {
        const section = btn.dataset.section;

        document.querySelectorAll('.nav-btn').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');

        document.querySelectorAll('.section').forEach(s => s.classList.remove('active'));
        document.getElementById(`section-${section}`).classList.add('active');

        if (section === 'history') loadHistory();
        if (section === 'blockchain') loadBlockchainStats();
    });
});

// ===== File Upload =====
uploadZone.addEventListener('click', () => fileInput.click());

uploadZone.addEventListener('dragover', (e) => {
    e.preventDefault();
    uploadZone.classList.add('dragging');
});

uploadZone.addEventListener('dragleave', () => {
    uploadZone.classList.remove('dragging');
});

uploadZone.addEventListener('drop', (e) => {
    e.preventDefault();
    uploadZone.classList.remove('dragging');
    if (e.dataTransfer.files.length > 0) {
        handleFileSelect(e.dataTransfer.files[0]);
    }
});

fileInput.addEventListener('change', (e) => {
    if (e.target.files.length > 0) {
        handleFileSelect(e.target.files[0]);
    }
});

function handleFileSelect(file) {
    const allowedExtensions = ['.jpg', '.jpeg', '.png', '.bmp', '.tiff', '.tif', '.pdf'];
    const ext = '.' + file.name.split('.').pop().toLowerCase();

    if (!allowedExtensions.includes(ext)) {
        alert(`Unsupported file type: ${ext}\nAllowed: ${allowedExtensions.join(', ')}`);
        return;
    }

    if (file.size > 20 * 1024 * 1024) {
        alert('File too large. Maximum size is 20MB.');
        return;
    }

    selectedFile = file;
    fileName.textContent = file.name;
    fileSize.textContent = formatFileSize(file.size);

    uploadZone.classList.add('hidden');
    filePreview.classList.remove('hidden');
}

fileRemove.addEventListener('click', () => {
    resetUpload();
});

btnNewVerify.addEventListener('click', () => {
    resetUpload();
    resultsContainer.classList.add('hidden');
    uploadContainer.classList.remove('hidden');
});

function resetUpload() {
    selectedFile = null;
    fileInput.value = '';
    uploadZone.classList.remove('hidden');
    filePreview.classList.add('hidden');
}

function formatFileSize(bytes) {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
}

// ===== Verification =====
btnVerify.addEventListener('click', async () => {
    if (!selectedFile) return;

    uploadContainer.classList.add('hidden');
    loadingContainer.classList.remove('hidden');
    resultsContainer.classList.add('hidden');

    // Animate loading steps
    animateLoadingSteps();

    const formData = new FormData();
    formData.append('file', selectedFile);

    try {
        const response = await fetch(`${API_BASE}/api/verify`, {
            method: 'POST',
            body: formData,
        });

        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || 'Verification failed');
        }

        const data = await response.json();

        loadingContainer.classList.add('hidden');
        displayResults(data);

    } catch (err) {
        loadingContainer.classList.add('hidden');
        uploadContainer.classList.remove('hidden');
        alert(`Error: ${err.message}`);
        console.error(err);
    }
});

function animateLoadingSteps() {
    const steps = [
        'step-ocr', 'step-logo', 'step-font', 'step-tamper',
        'step-layout', 'step-qr', 'step-meta', 'step-blockchain'
    ];

    steps.forEach((id, i) => {
        const el = document.getElementById(id);
        el.classList.remove('active', 'done');
    });

    let current = 0;
    const interval = setInterval(() => {
        if (current > 0) {
            document.getElementById(steps[current - 1]).classList.remove('active');
            document.getElementById(steps[current - 1]).classList.add('done');
        }
        if (current < steps.length) {
            document.getElementById(steps[current]).classList.add('active');
            current++;
        } else {
            clearInterval(interval);
        }
    }, 800);
}

// ===== Display Results =====
function displayResults(data) {
    resultsContainer.classList.remove('hidden');

    // Scroll to results
    resultsContainer.scrollIntoView({ behavior: 'smooth', block: 'start' });

    // Verdict gauge
    const score = Math.round(data.final_score);
    const verdict = data.verdict;
    const gaugeScore = document.getElementById('gauge-score');
    const gaugeFill = document.getElementById('gauge-fill');
    const verdictLabel = document.getElementById('verdict-label');

    // Add SVG gradient definition for gauge
    const gaugeSvg = document.querySelector('.gauge-svg');
    if (!gaugeSvg.querySelector('#gaugeGradient')) {
        const defs = document.createElementNS('http://www.w3.org/2000/svg', 'defs');
        const gradient = document.createElementNS('http://www.w3.org/2000/svg', 'linearGradient');
        gradient.setAttribute('id', 'gaugeGradient');
        gradient.innerHTML = `
            <stop offset="0%" stop-color="${getVerdictColor(verdict, 'start')}"/>
            <stop offset="100%" stop-color="${getVerdictColor(verdict, 'end')}"/>
        `;
        defs.appendChild(gradient);
        gaugeSvg.insertBefore(defs, gaugeSvg.firstChild);
    }

    // Animate score counter
    animateCounter(gaugeScore, 0, score, 1500);

    // Animate gauge fill
    const circumference = 2 * Math.PI * 85; // ~534
    const offset = circumference - (score / 100) * circumference;
    setTimeout(() => {
        gaugeFill.style.strokeDashoffset = offset;
    }, 100);

    // Verdict label
    verdictLabel.textContent = verdict;
    verdictLabel.className = 'verdict-label ' + verdict.toLowerCase();

    // Verdict info
    document.getElementById('verdict-explanation').textContent = data.explanation;
    document.getElementById('meta-filename').querySelector('span').textContent = data.filename;
    document.getElementById('meta-time').querySelector('span').textContent = data.processing_time_seconds + 's';

    // Strengths & Weaknesses
    const strengthsList = document.getElementById('strengths-list');
    const weaknessesList = document.getElementById('weaknesses-list');
    strengthsList.innerHTML = '';
    weaknessesList.innerHTML = '';

    if (data.strengths && data.strengths.length > 0) {
        data.strengths.forEach(s => {
            const li = document.createElement('li');
            li.textContent = s;
            strengthsList.appendChild(li);
        });
    } else {
        strengthsList.innerHTML = '<li>No strong indicators found</li>';
    }

    if (data.weaknesses && data.weaknesses.length > 0) {
        data.weaknesses.forEach(w => {
            const li = document.createElement('li');
            li.textContent = w;
            weaknessesList.appendChild(li);
        });
    } else {
        weaknessesList.innerHTML = '<li>No significant concerns</li>';
    }

    // Score Breakdown
    renderBreakdown(data.score_breakdown);

    // Analysis Details
    renderAnalysis(data.analysis);

    // Heatmap
    const heatmapSection = document.getElementById('heatmap-section');
    if (data.heatmap_base64) {
        heatmapSection.classList.remove('hidden');
        document.getElementById('heatmap-image').src = 'data:image/png;base64,' + data.heatmap_base64;
    } else {
        heatmapSection.classList.add('hidden');
    }

    // Blockchain
    renderBlockchainResult(data.blockchain);
}

function getVerdictColor(verdict, pos) {
    const colors = {
        REAL: { start: '#22c55e', end: '#4ade80' },
        SUSPICIOUS: { start: '#f59e0b', end: '#fbbf24' },
        FAKE: { start: '#ef4444', end: '#f87171' },
    };
    return (colors[verdict] || colors.SUSPICIOUS)[pos];
}

function animateCounter(el, from, to, duration) {
    const start = performance.now();
    const step = (timestamp) => {
        const progress = Math.min((timestamp - start) / duration, 1);
        const eased = 1 - Math.pow(1 - progress, 3); // ease-out cubic
        el.textContent = Math.round(from + (to - from) * eased);
        if (progress < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
}

function renderBreakdown(breakdown) {
    const grid = document.getElementById('breakdown-grid');
    grid.innerHTML = '';

    const moduleIcons = {
        ocr: '📝',
        logo: '🎯',
        font: '🔤',
        tampering: '🔬',
        layout: '📐',
        qr_barcode: '📱',
        metadata: '📋',
    };

    const moduleLabels = {
        ocr: 'OCR Text Analysis',
        logo: 'Logo Detection',
        font: 'Font Consistency',
        tampering: 'Tampering Detection',
        layout: 'Layout Analysis',
        qr_barcode: 'QR/Barcode Scan',
        metadata: 'Metadata Analysis',
    };

    for (const [module, info] of Object.entries(breakdown)) {
        const score = Math.round(info.raw_score);
        const weight = Math.round(info.weight * 100);
        const scoreClass = score >= 75 ? 'high' : score >= 50 ? 'mid' : 'low';

        const card = document.createElement('div');
        card.className = 'breakdown-card';
        card.innerHTML = `
            <div class="breakdown-header">
                <span class="breakdown-module">${moduleIcons[module] || '📊'} ${moduleLabels[module] || module}</span>
                <span class="breakdown-score-val score-${scoreClass}">${score}%</span>
            </div>
            <div class="breakdown-bar">
                <div class="breakdown-bar-fill bar-${scoreClass}" style="width: 0%" data-width="${score}%"></div>
            </div>
            <div class="breakdown-weight">Weight: ${weight}%</div>
        `;
        grid.appendChild(card);

        // Animate bar with delay
        setTimeout(() => {
            card.querySelector('.breakdown-bar-fill').style.width = score + '%';
        }, 300);
    }
}

function renderAnalysis(analysis) {
    const container = document.getElementById('analysis-cards');
    container.innerHTML = '';

    const moduleConfig = {
        ocr: { icon: '📝', title: 'OCR Text Extraction' },
        logo: { icon: '🎯', title: 'Logo Detection' },
        font: { icon: '🔤', title: 'Font Consistency' },
        tampering: { icon: '🔬', title: 'Tampering Detection' },
        layout: { icon: '📐', title: 'Layout Analysis' },
        qr_barcode: { icon: '📱', title: 'QR/Barcode Scanner' },
        digital_signature: { icon: '✍️', title: 'Digital Signature' },
        metadata: { icon: '📋', title: 'Metadata Analysis' },
        heatmap: { icon: '🔥', title: 'Forgery Heatmap' },
    };

    for (const [module, data] of Object.entries(analysis)) {
        const config = moduleConfig[module] || { icon: '📊', title: module };
        const card = document.createElement('div');
        card.className = 'analysis-card';

        let detailsHTML = '';

        // Show details array
        if (data.details && data.details.length > 0) {
            data.details.forEach(d => {
                detailsHTML += `<div class="analysis-detail">${d}</div>`;
            });
        }

        // Show specific fields
        if (data.full_text) {
            const truncated = data.full_text.length > 200 ? data.full_text.substring(0, 200) + '...' : data.full_text;
            detailsHTML += `<div class="analysis-detail"><strong>Extracted Text:</strong> ${truncated}</div>`;
        }

        if (data.detected_entities && data.detected_entities.university_name) {
            detailsHTML += `<div class="analysis-detail"><strong>University:</strong> ${data.detected_entities.university_name}</div>`;
        }

        if (data.detected_entities && data.detected_entities.degree) {
            detailsHTML += `<div class="analysis-detail"><strong>Degree:</strong> ${data.detected_entities.degree}</div>`;
        }

        if (data.codes_found !== undefined) {
            detailsHTML += `<div class="analysis-detail"><strong>Codes Found:</strong> ${data.codes_found}</div>`;
        }

        if (data.verification_status && data.verification_status !== 'not_found') {
            detailsHTML += `<div class="analysis-detail"><strong>QR Verification:</strong> ${data.verification_status}</div>`;
        }

        if (data.editing_software_detected) {
            detailsHTML += `<div class="analysis-detail" style="color: var(--danger);">⚠️ Editing software detected in file metadata</div>`;
        }

        if (data.error) {
            detailsHTML += `<div class="analysis-detail" style="color: var(--text-muted);">⚡ ${data.error}</div>`;
        }

        if (data.score !== undefined) {
            const scoreClass = data.score >= 75 ? 'high' : data.score >= 50 ? 'mid' : 'low';
            detailsHTML += `<div class="analysis-detail"><strong>Module Score:</strong> <span class="score-${scoreClass}">${Math.round(data.score)}%</span></div>`;
        }

        card.innerHTML = `
            <div class="analysis-card-title">${config.icon} ${config.title}</div>
            ${detailsHTML || '<div class="analysis-detail">No additional details available.</div>'}
        `;

        container.appendChild(card);
    }
}

function renderBlockchainResult(blockchain) {
    const card = document.getElementById('blockchain-card');
    if (!blockchain || blockchain.error) {
        card.innerHTML = '<p style="color: var(--text-muted);">Blockchain registration unavailable.</p>';
        return;
    }

    const statusText = blockchain.status === 'already_registered'
        ? '🔄 This certificate was previously registered'
        : '✅ Successfully registered on blockchain';

    card.innerHTML = `
        <p style="margin-bottom: 0.5rem; font-weight: 600;">${statusText}</p>
        <div class="blockchain-hash">
            <strong>Certificate Hash:</strong><br>${blockchain.certificate_hash || 'N/A'}
        </div>
        <div class="blockchain-hash" style="margin-top: 0.5rem;">
            <strong>Block Hash:</strong><br>${blockchain.block_hash || 'N/A'}
        </div>
    `;
}

// ===== History =====
async function loadHistory() {
    try {
        const res = await fetch(`${API_BASE}/api/history`);
        const data = await res.json();

        const container = document.getElementById('history-table-container');

        if (!data.records || data.records.length === 0) {
            container.innerHTML = '<p class="history-empty">No verifications yet. Upload a certificate to get started.</p>';
            return;
        }

        let html = `
            <table class="history-table">
                <thead>
                    <tr>
                        <th>#</th>
                        <th>Filename</th>
                        <th>Score</th>
                        <th>Verdict</th>
                        <th>Date</th>
                        <th>Blockchain Hash</th>
                    </tr>
                </thead>
                <tbody>
        `;

        data.records.forEach((r, i) => {
            const badgeClass = r.verdict === 'REAL' ? 'badge-real' : r.verdict === 'FAKE' ? 'badge-fake' : 'badge-suspicious';
            const date = r.upload_time ? new Date(r.upload_time).toLocaleString() : 'N/A';
            const hash = r.blockchain_hash ? r.blockchain_hash.substring(0, 16) + '...' : 'N/A';

            html += `
                <tr>
                    <td>${r.id}</td>
                    <td>${r.filename}</td>
                    <td><strong>${Math.round(r.confidence_score)}%</strong></td>
                    <td><span class="badge ${badgeClass}">${r.verdict}</span></td>
                    <td>${date}</td>
                    <td style="font-family: monospace; font-size: 0.8rem; color: var(--accent-primary);">${hash}</td>
                </tr>
            `;
        });

        html += '</tbody></table>';
        container.innerHTML = html;
    } catch (err) {
        console.error('Failed to load history:', err);
    }
}

// ===== Blockchain Verification =====
document.getElementById('btn-blockchain-verify').addEventListener('click', async () => {
    const hash = document.getElementById('blockchain-hash-input').value.trim();
    if (!hash) {
        alert('Please enter a certificate hash.');
        return;
    }

    const resultDiv = document.getElementById('blockchain-verify-result');
    resultDiv.classList.remove('hidden');
    resultDiv.innerHTML = '<p>Verifying...</p>';

    try {
        const res = await fetch(`${API_BASE}/api/blockchain/verify/${hash}`);
        const data = await res.json();

        if (data.verified) {
            resultDiv.innerHTML = `
                <p style="color: var(--success); font-weight: 600; font-size: 1.1rem;">✅ Certificate Verified!</p>
                <p style="color: var(--text-secondary); margin-top: 0.5rem;">Filename: ${data.filename}</p>
                <p style="color: var(--text-secondary);">Registered: ${data.registered_at ? new Date(data.registered_at).toLocaleString() : 'N/A'}</p>
                <div class="blockchain-hash" style="margin-top: 0.5rem;">Block Hash: ${data.block_hash}</div>
            `;
        } else {
            resultDiv.innerHTML = `
                <p style="color: var(--danger); font-weight: 600; font-size: 1.1rem;">❌ Certificate Not Found</p>
                <p style="color: var(--text-secondary); margin-top: 0.5rem;">${data.message || 'This hash is not registered in our blockchain.'}</p>
            `;
        }
    } catch (err) {
        resultDiv.innerHTML = `<p style="color: var(--danger);">Error: ${err.message}</p>`;
    }
});

async function loadBlockchainStats() {
    try {
        const res = await fetch(`${API_BASE}/api/blockchain/info`);
        const data = await res.json();

        document.getElementById('blockchain-stats').innerHTML = `
            <h3 style="margin-bottom: 0.5rem;">📊 Blockchain Stats</h3>
            <p style="color: var(--text-secondary);">Total registered certificates: <strong style="color: var(--accent-primary);">${data.total_blocks || 0}</strong></p>
            <p style="color: var(--text-secondary);">Chain status: <span style="color: var(--success);">✓ Valid</span></p>
        `;
    } catch (err) {
        console.error('Failed to load blockchain stats:', err);
    }
}
