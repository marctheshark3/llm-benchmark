/**
 * LLM Benchmark — Main Application Logic
 * Data loading, filtering, state management, star background
 */

// ============ STATE ============
const state = {
    allRuns: [],        // All benchmark run files
    currentRun: null,   // Currently selected run data
    activeModels: new Set(),
    selectedMetric: 'generation_tps',
    selectedCategory: 'all',
    modelColors: {},
    gauges: [],
};

// ============ STAR BACKGROUND ============
function initStars() {
    const canvas = document.getElementById('stars-canvas');
    const ctx = canvas.getContext('2d');
    let stars = [];
    let animId;

    function resize() {
        canvas.width = window.innerWidth;
        canvas.height = window.innerHeight;
    }

    function createStars(count) {
        stars = [];
        for (let i = 0; i < count; i++) {
            stars.push({
                x: Math.random() * canvas.width,
                y: Math.random() * canvas.height,
                r: Math.random() * 1.5 + 0.3,
                alpha: Math.random() * 0.6 + 0.1,
                speed: Math.random() * 0.3 + 0.05,
                twinkleSpeed: Math.random() * 0.02 + 0.005,
                twinklePhase: Math.random() * Math.PI * 2,
            });
        }
    }

    function draw() {
        ctx.clearRect(0, 0, canvas.width, canvas.height);

        // Subtle nebula gradient
        const grad = ctx.createRadialGradient(
            canvas.width * 0.3, canvas.height * 0.4, 0,
            canvas.width * 0.3, canvas.height * 0.4, canvas.width * 0.5
        );
        grad.addColorStop(0, 'rgba(0, 240, 255, 0.015)');
        grad.addColorStop(0.5, 'rgba(170, 0, 255, 0.008)');
        grad.addColorStop(1, 'transparent');
        ctx.fillStyle = grad;
        ctx.fillRect(0, 0, canvas.width, canvas.height);

        const time = Date.now() / 1000;

        stars.forEach(star => {
            const twinkle = Math.sin(time * star.twinkleSpeed * 10 + star.twinklePhase) * 0.3 + 0.7;
            const alpha = star.alpha * twinkle;

            ctx.beginPath();
            ctx.arc(star.x, star.y, star.r, 0, Math.PI * 2);
            ctx.fillStyle = `rgba(200, 220, 255, ${alpha})`;
            ctx.fill();

            // Slight drift
            star.y -= star.speed * 0.1;
            if (star.y < -5) {
                star.y = canvas.height + 5;
                star.x = Math.random() * canvas.width;
            }
        });

        animId = requestAnimationFrame(draw);
    }

    resize();
    createStars(180);
    draw();

    window.addEventListener('resize', () => {
        resize();
        createStars(180);
    });
}

// ============ DATA LOADING ============
async function loadBenchmarkRuns() {
    try {
        const resp = await fetch('/api/results');
        if (!resp.ok) throw new Error('Failed to fetch results');
        const files = await resp.json();

        if (files.length === 0) return [];

        const runs = [];
        for (const file of files) {
            try {
                const r = await fetch(`/api/results/${file}`);
                if (r.ok) {
                    const data = await r.json();
                    data._filename = file;
                    runs.push(data);
                }
            } catch (e) {
                console.warn(`Failed to load ${file}:`, e);
            }
        }

        // Sort by timestamp (newest first)
        runs.sort((a, b) => {
            const ta = a.meta?.timestamp || '';
            const tb = b.meta?.timestamp || '';
            return tb.localeCompare(ta);
        });

        return runs;
    } catch (e) {
        console.warn('Could not load benchmark results:', e);
        return [];
    }
}

// ============ SAMPLE DATA ============
function generateSampleData() {
    const models = ['qwen2.5:7b', 'qwen2.5:3b', 'nemotron-3-nano:30b'];
    const categories = ['short_qa', 'reasoning', 'code', 'creative', 'summarization', 'instruction'];
    const promptNames = {
        short_qa: ['capital_city', 'science_fact', 'definition'],
        reasoning: ['logic_puzzle', 'math_word_problem'],
        code: ['fibonacci', 'binary_search', 'linked_list'],
        creative: ['short_story', 'poem'],
        summarization: ['technical_summary', 'article_summary'],
        instruction: ['data_pipeline', 'deploy_guide'],
    };

    const baseStats = {
        'qwen2.5:7b': { ttft: 180, prefill: 320, gen: 42, overall: 38 },
        'qwen2.5:3b': { ttft: 95, prefill: 580, gen: 68, overall: 55 },
        'nemotron-3-nano:30b': { ttft: 350, prefill: 180, gen: 25, overall: 22 },
    };

    const results = [];
    models.forEach(model => {
        const base = baseStats[model];
        categories.forEach(cat => {
            const names = promptNames[cat] || ['test'];
            names.forEach(name => {
                const jitter = () => (Math.random() - 0.5) * 0.2 + 1;  // +/- 10%
                const catMultiplier = cat === 'summarization' ? 1.4 : cat === 'short_qa' ? 0.7 : 1;

                const iterations = Array.from({ length: 3 }, () => ({
                    ttft_ms: base.ttft * catMultiplier * jitter(),
                    prefill_tps: base.prefill / catMultiplier * jitter(),
                    generation_tps: base.gen * jitter(),
                    overall_tps: base.overall * jitter(),
                    total_latency_ms: (base.ttft * catMultiplier + 4000) * jitter(),
                    prompt_tokens: Math.round(50 * catMultiplier * jitter()),
                    output_tokens: Math.round(200 * jitter()),
                }));

                const computeMetricStats = (key) => {
                    const vals = iterations.map(it => it[key]).sort((a, b) => a - b);
                    const mean = vals.reduce((a, b) => a + b) / vals.length;
                    return {
                        mean: Math.round(mean * 100) / 100,
                        median: vals[Math.floor(vals.length / 2)],
                        p95: vals[Math.min(Math.floor(vals.length * 0.95), vals.length - 1)],
                        std: vals.length > 1 ? Math.sqrt(vals.reduce((s, v) => s + (v - mean) ** 2, 0) / (vals.length - 1)) : 0,
                        min: vals[0],
                        max: vals[vals.length - 1],
                    };
                };

                results.push({
                    model,
                    model_size: model.includes('7b') ? '4.7 GB' : model.includes('3b') ? '1.9 GB' : '24.0 GB',
                    prompt_category: cat,
                    prompt_name: name,
                    prompt_tokens: iterations[0].prompt_tokens,
                    output_tokens: iterations[0].output_tokens,
                    iterations,
                    stats: {
                        ttft_ms: computeMetricStats('ttft_ms'),
                        prefill_tps: computeMetricStats('prefill_tps'),
                        generation_tps: computeMetricStats('generation_tps'),
                        overall_tps: computeMetricStats('overall_tps'),
                        total_latency_ms: computeMetricStats('total_latency_ms'),
                    },
                });
            });
        });
    });

    return {
        meta: {
            timestamp: new Date().toISOString(),
            gpu: 'NVIDIA GB10 (Sample Data)',
            ollama_version: '0.18.2',
            hostname: 'sample',
        },
        results,
        _filename: 'sample_data.json',
        _isSample: true,
    };
}

// ============ UI SETUP ============
function setupControls() {
    // Run selector
    const runSel = document.getElementById('run-selector');
    runSel.innerHTML = '';
    state.allRuns.forEach((run, i) => {
        const opt = document.createElement('option');
        opt.value = i;
        const date = run.meta?.timestamp ? new Date(run.meta.timestamp).toLocaleString() : run._filename;
        opt.textContent = run._isSample ? 'Sample Data' : date;
        runSel.appendChild(opt);
    });
    runSel.addEventListener('change', () => {
        state.currentRun = state.allRuns[parseInt(runSel.value)];
        onDataChanged();
    });

    // Category filter
    const catSel = document.getElementById('category-filter');
    catSel.addEventListener('change', () => {
        state.selectedCategory = catSel.value;
        renderAll();
    });

    // Metric selector
    const metricSel = document.getElementById('metric-selector');
    metricSel.addEventListener('change', () => {
        state.selectedMetric = metricSel.value;
        renderAll();
    });
}

function onDataChanged() {
    const run = state.currentRun;
    if (!run) return;

    // Update meta
    document.getElementById('meta-gpu').textContent = `GPU: ${run.meta?.gpu || '—'}`;
    document.getElementById('meta-ollama').textContent = `Ollama: ${run.meta?.ollama_version || '—'}`;
    document.getElementById('meta-date').textContent = `Date: ${run.meta?.timestamp ? new Date(run.meta.timestamp).toLocaleDateString() : '—'}`;

    // Discover models and categories
    const models = [...new Set(run.results.map(r => r.model))];
    const categories = [...new Set(run.results.map(r => r.prompt_category))];

    // Model colors
    state.modelColors = getModelColors(models);
    state.activeModels = new Set(models);

    // Model chips
    const chipsContainer = document.getElementById('model-chips');
    chipsContainer.innerHTML = '';
    models.forEach(model => {
        const chip = document.createElement('span');
        chip.className = 'model-chip active';
        chip.textContent = model;
        const color = state.modelColors[model];
        chip.style.borderColor = color;
        chip.style.color = color;
        chip.style.setProperty('--chip-color', color);
        chip.style.background = color + '15';
        chip.dataset.model = model;

        chip.addEventListener('click', () => {
            if (state.activeModels.has(model)) {
                state.activeModels.delete(model);
                chip.classList.remove('active');
            } else {
                state.activeModels.add(model);
                chip.classList.add('active');
            }
            renderAll();
        });

        chipsContainer.appendChild(chip);
    });

    // Category dropdown
    const catSel = document.getElementById('category-filter');
    const currentCat = catSel.value;
    catSel.innerHTML = '<option value="all">All Categories</option>';
    categories.forEach(cat => {
        const opt = document.createElement('option');
        opt.value = cat;
        opt.textContent = cat;
        catSel.appendChild(opt);
    });
    if (categories.includes(currentCat)) catSel.value = currentCat;

    // Show timeline if multiple runs
    const timelineSection = document.getElementById('timeline-section');
    if (state.allRuns.length > 1 && !state.allRuns[0]._isSample) {
        timelineSection.style.display = 'block';
    }

    renderAll();
}

function getFilteredData() {
    if (!state.currentRun) return [];
    return state.currentRun.results.filter(r => {
        if (!state.activeModels.has(r.model)) return false;
        if (state.selectedCategory !== 'all' && r.prompt_category !== state.selectedCategory) return false;
        return true;
    });
}

// ============ RENDER ALL ============
function renderAll() {
    const data = getFilteredData();
    if (data.length === 0) return;

    const metric = state.selectedMetric;
    const colors = state.modelColors;

    // Gauges
    const gaugeData = {};
    const models = [...state.activeModels];
    models.forEach(model => {
        const rows = data.filter(r => r.model === model);
        const avg = rows.reduce((s, r) => s + (r.stats[metric]?.mean || 0), 0) / (rows.length || 1);
        const sizeRow = rows[0];
        gaugeData[model] = { value: avg, size: sizeRow?.model_size || '' };
    });

    // Destroy old gauges
    state.gauges.forEach(g => g.destroy && g.destroy());
    state.gauges = createGauges(
        document.getElementById('gauges-container'),
        gaugeData, metric, colors
    );

    // Racing bars
    renderRacingBars('racing-bars', data, metric, colors);

    // Radar
    renderRadarChart('radar-chart', data, colors);

    // Heatmap
    renderHeatmap('heatmap', data, metric, colors);

    // Scatter
    renderScatterPlot('scatter-plot', data, colors);

    // Timeline
    if (state.allRuns.length > 1) {
        renderTimeline('timeline', state.allRuns, metric, colors);
    }

    // Results table
    renderTable(data, metric, colors);
}

// ============ RESULTS TABLE ============
function renderTable(data, metric, colors) {
    const tbody = document.getElementById('results-tbody');
    tbody.innerHTML = '';

    // Find best values per metric per category for highlighting
    const bestPerCat = {};
    const lowerIsBetter = new Set(['ttft_ms', 'total_latency_ms']);
    const allMetrics = ['ttft_ms', 'prefill_tps', 'generation_tps', 'overall_tps', 'total_latency_ms'];

    data.forEach(d => {
        if (!bestPerCat[d.prompt_category]) bestPerCat[d.prompt_category] = {};
        allMetrics.forEach(m => {
            const val = d.stats[m]?.mean || 0;
            const current = bestPerCat[d.prompt_category][m];
            if (current === undefined ||
                (lowerIsBetter.has(m) ? val < current : val > current)) {
                bestPerCat[d.prompt_category][m] = val;
            }
        });
    });

    data.forEach(d => {
        const tr = document.createElement('tr');
        const color = colors[d.model] || '#00f0ff';

        const isBest = (m) => {
            const val = d.stats[m]?.mean || 0;
            return val === bestPerCat[d.prompt_category]?.[m] && data.filter(x => x.prompt_category === d.prompt_category).length > 1;
        };

        tr.innerHTML = `
            <td class="model-cell" style="color:${color}">${d.model}</td>
            <td>${d.prompt_category}</td>
            <td>${d.prompt_name}</td>
            <td class="num-cell ${isBest('ttft_ms') ? 'best-value' : ''}">${(d.stats.ttft_ms?.mean || 0).toFixed(1)}</td>
            <td class="num-cell ${isBest('prefill_tps') ? 'best-value' : ''}">${(d.stats.prefill_tps?.mean || 0).toFixed(1)}</td>
            <td class="num-cell ${isBest('generation_tps') ? 'best-value' : ''}">${(d.stats.generation_tps?.mean || 0).toFixed(1)}</td>
            <td class="num-cell ${isBest('overall_tps') ? 'best-value' : ''}">${(d.stats.overall_tps?.mean || 0).toFixed(1)}</td>
            <td class="num-cell ${isBest('total_latency_ms') ? 'best-value' : ''}">${(d.stats.total_latency_ms?.mean || 0).toFixed(0)}</td>
            <td class="num-cell">${d.prompt_tokens}</td>
            <td class="num-cell">${d.output_tokens}</td>
        `;
        tbody.appendChild(tr);
    });
}

// ============ INIT ============
async function init() {
    initStars();

    const runs = await loadBenchmarkRuns();
    state.allRuns = runs;

    const overlay = document.getElementById('no-data-overlay');
    const sampleBtn = document.getElementById('load-sample-btn');

    if (runs.length > 0) {
        overlay.classList.add('hidden');
        state.currentRun = runs[0];
        setupControls();
        onDataChanged();
    } else {
        // Show no-data overlay
        sampleBtn.addEventListener('click', () => {
            const sample = generateSampleData();
            state.allRuns = [sample];
            state.currentRun = sample;
            overlay.classList.add('hidden');
            setupControls();
            onDataChanged();
        });
    }
}

document.addEventListener('DOMContentLoaded', init);
