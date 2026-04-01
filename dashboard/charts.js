/**
 * D3.js Chart Renderers — Neon Observatory Theme
 * Racing Bars, Radar, Heatmap, Scatter Plot, Timeline
 */

const CHART_COLORS = [
    '#00f0ff', '#ff00aa', '#00ff88', '#ffaa00',
    '#aa55ff', '#ff6655', '#88ddff', '#aaff00',
];

function getModelColor(model, modelList) {
    const idx = modelList.indexOf(model);
    return CHART_COLORS[idx % CHART_COLORS.length];
}

function getModelColors(modelList) {
    const colors = {};
    modelList.forEach((m, i) => colors[m] = CHART_COLORS[i % CHART_COLORS.length]);
    return colors;
}

/** Create a shared tooltip div */
function createTooltip() {
    let tip = document.querySelector('.d3-tooltip');
    if (!tip) {
        tip = document.createElement('div');
        tip.className = 'd3-tooltip';
        tip.style.opacity = '0';
        document.body.appendChild(tip);
    }
    return tip;
}

function showTooltip(tip, html, event) {
    tip.innerHTML = html;
    tip.style.opacity = '1';
    tip.style.left = (event.pageX + 14) + 'px';
    tip.style.top = (event.pageY - 14) + 'px';
}

function hideTooltip(tip) {
    tip.style.opacity = '0';
}

// ============================
// 1. RACING BARS
// ============================
function renderRacingBars(containerId, data, metric, modelColors) {
    const container = document.getElementById(containerId);
    container.innerHTML = '';

    const metricLabels = {
        generation_tps: 'Generation (tok/s)',
        prefill_tps: 'Prefill (tok/s)',
        overall_tps: 'Overall (tok/s)',
        ttft_ms: 'Time to First Token (ms)',
        total_latency_ms: 'Total Latency (ms)',
    };

    // Aggregate: avg per model
    const modelAvg = {};
    data.forEach(d => {
        if (!modelAvg[d.model]) modelAvg[d.model] = { sum: 0, count: 0 };
        const val = d.stats[metric]?.mean || 0;
        modelAvg[d.model].sum += val;
        modelAvg[d.model].count += 1;
    });

    let barData = Object.entries(modelAvg).map(([model, s]) => ({
        model,
        value: s.count > 0 ? s.sum / s.count : 0,
    }));

    // For latency metrics, lower is better — but bar length = value
    const lowerIsBetter = metric === 'ttft_ms' || metric === 'total_latency_ms';
    barData.sort((a, b) => lowerIsBetter ? a.value - b.value : b.value - a.value);

    const margin = { top: 30, right: 120, bottom: 30, left: 200 };
    const width = container.clientWidth - margin.left - margin.right;
    const barHeight = 40;
    const gap = 12;
    const height = barData.length * (barHeight + gap);

    const svg = d3.select(`#${containerId}`)
        .append('svg')
        .attr('width', width + margin.left + margin.right)
        .attr('height', height + margin.top + margin.bottom);

    const g = svg.append('g')
        .attr('transform', `translate(${margin.left},${margin.top})`);

    // Title
    svg.append('text')
        .attr('x', margin.left)
        .attr('y', 20)
        .attr('fill', 'rgba(255,255,255,0.4)')
        .attr('font-size', '12px')
        .attr('font-family', 'monospace')
        .text(metricLabels[metric] || metric);

    const maxVal = d3.max(barData, d => d.value) || 1;
    const x = d3.scaleLinear().domain([0, maxVal * 1.1]).range([0, width]);

    const tip = createTooltip();

    barData.forEach((d, i) => {
        const y = i * (barHeight + gap);
        const color = modelColors[d.model] || '#00f0ff';

        // Glow background bar
        const glowGrad = svg.append('defs').append('linearGradient')
            .attr('id', `bar-glow-${i}`)
            .attr('x1', '0%').attr('x2', '100%');
        glowGrad.append('stop').attr('offset', '0%').attr('stop-color', color).attr('stop-opacity', 0.4);
        glowGrad.append('stop').attr('offset', '100%').attr('stop-color', color).attr('stop-opacity', 0.05);

        // Background track
        g.append('rect')
            .attr('x', 0).attr('y', y)
            .attr('width', width).attr('height', barHeight)
            .attr('fill', 'rgba(255,255,255,0.02)')
            .attr('rx', 6);

        // Value bar — animate from 0
        const bar = g.append('rect')
            .attr('x', 0).attr('y', y)
            .attr('width', 0)
            .attr('height', barHeight)
            .attr('fill', `url(#bar-glow-${i})`)
            .attr('rx', 6)
            .style('filter', `drop-shadow(0 0 8px ${color}40)`);

        bar.transition()
            .duration(1200)
            .delay(i * 100)
            .ease(d3.easeCubicOut)
            .attr('width', x(d.value));

        // Neon leading edge
        const edge = g.append('rect')
            .attr('x', 0).attr('y', y)
            .attr('width', 3).attr('height', barHeight)
            .attr('fill', color)
            .attr('rx', 1)
            .style('filter', `drop-shadow(0 0 12px ${color})`);

        edge.transition()
            .duration(1200)
            .delay(i * 100)
            .ease(d3.easeCubicOut)
            .attr('x', x(d.value) - 3);

        // Model label (left)
        g.append('text')
            .attr('x', -10)
            .attr('y', y + barHeight / 2)
            .attr('text-anchor', 'end')
            .attr('dominant-baseline', 'central')
            .attr('fill', color)
            .attr('font-family', 'monospace')
            .attr('font-size', '13px')
            .attr('font-weight', '600')
            .text(d.model);

        // Value label (right of bar)
        const valText = g.append('text')
            .attr('x', x(d.value) + 10)
            .attr('y', y + barHeight / 2)
            .attr('dominant-baseline', 'central')
            .attr('fill', 'rgba(255,255,255,0.6)')
            .attr('font-family', 'monospace')
            .attr('font-size', '13px')
            .attr('font-weight', '700')
            .style('opacity', 0)
            .text(d.value.toFixed(1));

        valText.transition()
            .duration(400)
            .delay(i * 100 + 1000)
            .style('opacity', 1);

        // Rank badge
        const rank = lowerIsBetter ? i + 1 : i + 1;
        const rankColors = ['#00ff88', '#ffaa00', '#ff6655'];
        g.append('text')
            .attr('x', width + 50)
            .attr('y', y + barHeight / 2)
            .attr('dominant-baseline', 'central')
            .attr('text-anchor', 'center')
            .attr('fill', rankColors[i] || 'rgba(255,255,255,0.3)')
            .attr('font-family', 'monospace')
            .attr('font-size', '14px')
            .attr('font-weight', '700')
            .text(`#${rank}`);

        // Hover interaction
        const hitArea = g.append('rect')
            .attr('x', 0).attr('y', y)
            .attr('width', width + margin.right).attr('height', barHeight)
            .attr('fill', 'transparent')
            .style('cursor', 'pointer');

        hitArea.on('mousemove', (event) => {
            showTooltip(tip, `
                <div class="tip-label">${d.model}</div>
                <div class="tip-value" style="color:${color}">${d.value.toFixed(2)} ${metric.includes('ms') ? 'ms' : 'tok/s'}</div>
            `, event);
        }).on('mouseleave', () => hideTooltip(tip));
    });
}

// ============================
// 2. RADAR CHART
// ============================
function renderRadarChart(containerId, data, modelColors) {
    const container = document.getElementById(containerId);
    container.innerHTML = '';

    const metrics = ['ttft_ms', 'prefill_tps', 'generation_tps', 'overall_tps', 'total_latency_ms'];
    const metricNames = ['TTFT', 'Prefill', 'Gen Speed', 'Overall', 'Latency'];
    const invertMetrics = new Set(['ttft_ms', 'total_latency_ms']); // lower is better

    // Aggregate per model
    const models = [...new Set(data.map(d => d.model))];
    const modelData = {};

    models.forEach(model => {
        const rows = data.filter(d => d.model === model);
        modelData[model] = {};
        metrics.forEach(m => {
            const vals = rows.map(r => r.stats[m]?.mean || 0).filter(v => v > 0);
            modelData[model][m] = vals.length > 0 ? vals.reduce((a, b) => a + b) / vals.length : 0;
        });
    });

    // Normalize 0-1
    const maxPerMetric = {};
    metrics.forEach(m => {
        maxPerMetric[m] = Math.max(...models.map(model => modelData[model][m])) || 1;
    });

    const size = Math.min(container.clientWidth, 450);
    const cx = size / 2;
    const cy = size / 2;
    const r = size * 0.35;
    const levels = 5;

    const svg = d3.select(`#${containerId}`)
        .append('svg')
        .attr('width', size)
        .attr('height', size);

    const g = svg.append('g').attr('transform', `translate(${cx},${cy})`);

    const angleSlice = (Math.PI * 2) / metrics.length;

    // Grid levels
    for (let level = 1; level <= levels; level++) {
        const lr = (r / levels) * level;
        const points = metrics.map((_, i) => {
            const angle = angleSlice * i - Math.PI / 2;
            return [lr * Math.cos(angle), lr * Math.sin(angle)];
        });

        g.append('polygon')
            .attr('points', points.map(p => p.join(',')).join(' '))
            .attr('fill', 'none')
            .attr('stroke', `rgba(255,255,255,${level === levels ? 0.12 : 0.05})`)
            .attr('stroke-width', 1);
    }

    // Axis lines + labels
    metrics.forEach((m, i) => {
        const angle = angleSlice * i - Math.PI / 2;
        const x2 = r * Math.cos(angle);
        const y2 = r * Math.sin(angle);

        g.append('line')
            .attr('x1', 0).attr('y1', 0)
            .attr('x2', x2).attr('y2', y2)
            .attr('stroke', 'rgba(255,255,255,0.08)')
            .attr('stroke-width', 1);

        const labelR = r + 20;
        g.append('text')
            .attr('x', labelR * Math.cos(angle))
            .attr('y', labelR * Math.sin(angle))
            .attr('text-anchor', 'middle')
            .attr('dominant-baseline', 'central')
            .attr('class', 'radar-axis-label')
            .text(metricNames[i]);
    });

    const tip = createTooltip();

    // Model polygons
    models.forEach((model, mi) => {
        const color = modelColors[model] || CHART_COLORS[mi];
        const points = metrics.map((m, i) => {
            let normalized = modelData[model][m] / maxPerMetric[m];
            if (invertMetrics.has(m)) normalized = 1 - normalized; // Invert: lower = better = bigger
            normalized = Math.max(normalized, 0.05); // Min visibility

            const angle = angleSlice * i - Math.PI / 2;
            return [r * normalized * Math.cos(angle), r * normalized * Math.sin(angle)];
        });

        // Filled area
        const area = g.append('polygon')
            .attr('points', points.map(p => '0,0').join(' '))
            .attr('fill', color + '15')
            .attr('stroke', color)
            .attr('stroke-width', 2)
            .style('filter', `drop-shadow(0 0 6px ${color}50)`)
            .style('cursor', 'pointer');

        // Animate polygon expansion
        area.transition()
            .duration(800)
            .delay(mi * 150)
            .attr('points', points.map(p => p.join(',')).join(' '));

        // Data points
        points.forEach((p, i) => {
            const dot = g.append('circle')
                .attr('cx', 0).attr('cy', 0)
                .attr('r', 4)
                .attr('fill', color)
                .style('filter', `drop-shadow(0 0 4px ${color})`)
                .style('cursor', 'pointer');

            dot.transition()
                .duration(800)
                .delay(mi * 150)
                .attr('cx', p[0]).attr('cy', p[1]);

            dot.on('mousemove', (event) => {
                const val = modelData[model][metrics[i]];
                showTooltip(tip, `
                    <div class="tip-label">${model} — ${metricNames[i]}</div>
                    <div class="tip-value" style="color:${color}">${val.toFixed(2)} ${metrics[i].includes('ms') ? 'ms' : 'tok/s'}</div>
                `, event);
            }).on('mouseleave', () => hideTooltip(tip));
        });

        // Hover: highlight this model
        area.on('mouseenter', () => {
            area.attr('fill', color + '30').attr('stroke-width', 3);
        }).on('mouseleave', () => {
            area.attr('fill', color + '15').attr('stroke-width', 2);
        }).on('mousemove', (event) => {
            const vals = metrics.map((m, i) => `${metricNames[i]}: ${modelData[model][m].toFixed(1)}`).join('<br>');
            showTooltip(tip, `
                <div class="tip-label">${model}</div>
                <div style="margin-top:4px; line-height:1.6">${vals}</div>
            `, event);
        });
    });
}

// ============================
// 3. HEATMAP
// ============================
function renderHeatmap(containerId, data, metric, modelColors) {
    const container = document.getElementById(containerId);
    container.innerHTML = '';

    const models = [...new Set(data.map(d => d.model))];
    const categories = [...new Set(data.map(d => d.prompt_category))];

    // Build matrix
    const matrix = {};
    data.forEach(d => {
        const key = `${d.model}__${d.prompt_category}`;
        if (!matrix[key]) matrix[key] = [];
        matrix[key].push(d.stats[metric]?.mean || 0);
    });

    const cellData = [];
    let maxVal = 0;
    models.forEach(model => {
        categories.forEach(cat => {
            const vals = matrix[`${model}__${cat}`] || [0];
            const avg = vals.reduce((a, b) => a + b) / vals.length;
            cellData.push({ model, category: cat, value: avg });
            if (avg > maxVal) maxVal = avg;
        });
    });

    const margin = { top: 10, right: 20, bottom: 80, left: 160 };
    const cellSize = 50;
    const width = categories.length * cellSize;
    const height = models.length * cellSize;

    const svg = d3.select(`#${containerId}`)
        .append('svg')
        .attr('width', width + margin.left + margin.right)
        .attr('height', height + margin.top + margin.bottom);

    const g = svg.append('g')
        .attr('transform', `translate(${margin.left},${margin.top})`);

    const lowerIsBetter = metric === 'ttft_ms' || metric === 'total_latency_ms';

    // Color scale
    const colorScale = lowerIsBetter
        ? d3.scaleSequential(d3.interpolateRgbBasis(['#00ff88', '#ffaa00', '#ff3355'])).domain([0, maxVal])
        : d3.scaleSequential(d3.interpolateRgbBasis(['#ff3355', '#ffaa00', '#00ff88'])).domain([0, maxVal]);

    const tip = createTooltip();

    // Cells
    cellData.forEach(d => {
        const x = categories.indexOf(d.category) * cellSize;
        const y = models.indexOf(d.model) * cellSize;

        const cell = g.append('rect')
            .attr('x', x + 2).attr('y', y + 2)
            .attr('width', cellSize - 4).attr('height', cellSize - 4)
            .attr('rx', 6)
            .attr('fill', d.value > 0 ? colorScale(d.value) : 'rgba(255,255,255,0.03)')
            .attr('opacity', 0)
            .style('cursor', 'pointer');

        cell.transition()
            .duration(600)
            .delay(Math.random() * 400)
            .attr('opacity', d.value > 0 ? 0.85 : 0.3);

        // Value text
        if (d.value > 0) {
            g.append('text')
                .attr('x', x + cellSize / 2)
                .attr('y', y + cellSize / 2)
                .attr('text-anchor', 'middle')
                .attr('dominant-baseline', 'central')
                .attr('fill', 'white')
                .attr('font-family', 'monospace')
                .attr('font-size', '11px')
                .attr('font-weight', '600')
                .style('pointer-events', 'none')
                .text(d.value >= 100 ? d.value.toFixed(0) : d.value.toFixed(1));
        }

        cell.on('mousemove', (event) => {
            const color = modelColors[d.model] || '#00f0ff';
            showTooltip(tip, `
                <div class="tip-label">${d.model} — ${d.category}</div>
                <div class="tip-value" style="color:${color}">${d.value.toFixed(2)} ${metric.includes('ms') ? 'ms' : 'tok/s'}</div>
            `, event);
            cell.attr('opacity', 1).attr('stroke', '#fff').attr('stroke-width', 2);
        }).on('mouseleave', () => {
            hideTooltip(tip);
            cell.attr('opacity', 0.85).attr('stroke', 'none');
        });
    });

    // Y-axis labels (models)
    models.forEach((model, i) => {
        g.append('text')
            .attr('x', -10)
            .attr('y', i * cellSize + cellSize / 2)
            .attr('text-anchor', 'end')
            .attr('dominant-baseline', 'central')
            .attr('fill', modelColors[model] || '#00f0ff')
            .attr('font-family', 'monospace')
            .attr('font-size', '12px')
            .attr('font-weight', '600')
            .text(model);
    });

    // X-axis labels (categories)
    categories.forEach((cat, i) => {
        g.append('text')
            .attr('x', i * cellSize + cellSize / 2)
            .attr('y', height + 16)
            .attr('text-anchor', 'start')
            .attr('transform', `rotate(45, ${i * cellSize + cellSize / 2}, ${height + 16})`)
            .attr('fill', 'rgba(255,255,255,0.5)')
            .attr('font-family', 'monospace')
            .attr('font-size', '11px')
            .text(cat);
    });
}

// ============================
// 4. SCATTER PLOT
// ============================
function renderScatterPlot(containerId, data, modelColors) {
    const container = document.getElementById(containerId);
    container.innerHTML = '';

    const margin = { top: 30, right: 30, bottom: 60, left: 70 };
    const width = container.clientWidth - margin.left - margin.right;
    const height = 380;

    const svg = d3.select(`#${containerId}`)
        .append('svg')
        .attr('width', width + margin.left + margin.right)
        .attr('height', height + margin.top + margin.bottom);

    const g = svg.append('g')
        .attr('transform', `translate(${margin.left},${margin.top})`);

    // Each data point = one result row
    const points = data.map(d => ({
        model: d.model,
        ttft: d.stats.ttft_ms?.mean || 0,
        genSpeed: d.stats.generation_tps?.mean || 0,
        outputTokens: d.output_tokens || 100,
        category: d.prompt_category,
        promptName: d.prompt_name,
    }));

    const xMax = d3.max(points, d => d.ttft) * 1.15 || 1000;
    const yMax = d3.max(points, d => d.genSpeed) * 1.15 || 50;

    const x = d3.scaleLinear().domain([0, xMax]).range([0, width]);
    const y = d3.scaleLinear().domain([0, yMax]).range([height, 0]);
    const sizeScale = d3.scaleSqrt().domain([0, d3.max(points, d => d.outputTokens) || 500]).range([5, 20]);

    // Grid
    const xAxis = d3.axisBottom(x).ticks(6).tickSize(-height).tickFormat(d => d + 'ms');
    const yAxis = d3.axisLeft(y).ticks(6).tickSize(-width).tickFormat(d => d.toFixed(0));

    g.append('g')
        .attr('transform', `translate(0,${height})`)
        .call(xAxis)
        .selectAll('line').attr('stroke', 'rgba(255,255,255,0.05)');

    g.append('g')
        .call(yAxis)
        .selectAll('line').attr('stroke', 'rgba(255,255,255,0.05)');

    // Style axis text
    g.selectAll('.tick text').attr('fill', 'rgba(255,255,255,0.3)').attr('font-family', 'monospace').attr('font-size', '10px');
    g.selectAll('.domain').attr('stroke', 'rgba(255,255,255,0.1)');

    // Axis labels
    svg.append('text')
        .attr('x', margin.left + width / 2)
        .attr('y', height + margin.top + 48)
        .attr('text-anchor', 'middle')
        .attr('class', 'scatter-axis-label')
        .text('Time to First Token (ms) →');

    svg.append('text')
        .attr('x', 16)
        .attr('y', margin.top + height / 2)
        .attr('text-anchor', 'middle')
        .attr('transform', `rotate(-90, 16, ${margin.top + height / 2})`)
        .attr('class', 'scatter-axis-label')
        .text('↑ Generation Speed (tok/s)');

    // Quadrant labels
    const midX = width / 2;
    const midY = height / 2;

    const quadrants = [
        { x: midX * 0.5, y: midY * 0.3, text: 'Fast Start + Fast Gen', color: '#00ff8844' },
        { x: midX * 1.5, y: midY * 0.3, text: 'Slow Start + Fast Gen', color: '#ffaa0044' },
        { x: midX * 0.5, y: midY * 1.7, text: 'Fast Start + Slow Gen', color: '#ffaa0044' },
        { x: midX * 1.5, y: midY * 1.7, text: 'Slow Start + Slow Gen', color: '#ff335544' },
    ];

    quadrants.forEach(q => {
        g.append('text')
            .attr('x', q.x).attr('y', q.y)
            .attr('text-anchor', 'middle')
            .attr('class', 'scatter-quadrant-label')
            .attr('fill', q.color)
            .text(q.text);
    });

    // Quadrant divider lines
    g.append('line')
        .attr('x1', midX).attr('y1', 0).attr('x2', midX).attr('y2', height)
        .attr('stroke', 'rgba(255,255,255,0.04)').attr('stroke-dasharray', '4,4');
    g.append('line')
        .attr('x1', 0).attr('y1', midY).attr('x2', width).attr('y2', midY)
        .attr('stroke', 'rgba(255,255,255,0.04)').attr('stroke-dasharray', '4,4');

    const tip = createTooltip();

    // Data points
    points.forEach((d, i) => {
        const color = modelColors[d.model] || '#00f0ff';

        // Glow circle
        g.append('circle')
            .attr('cx', x(d.ttft)).attr('cy', y(d.genSpeed))
            .attr('r', sizeScale(d.outputTokens) + 4)
            .attr('fill', color + '15')
            .style('pointer-events', 'none');

        // Main dot
        const dot = g.append('circle')
            .attr('cx', x(d.ttft)).attr('cy', y(d.genSpeed))
            .attr('r', 0)
            .attr('fill', color + 'cc')
            .attr('stroke', color)
            .attr('stroke-width', 1.5)
            .style('filter', `drop-shadow(0 0 4px ${color}60)`)
            .style('cursor', 'pointer');

        dot.transition()
            .duration(600)
            .delay(i * 30)
            .ease(d3.easeBackOut)
            .attr('r', sizeScale(d.outputTokens));

        dot.on('mousemove', (event) => {
            showTooltip(tip, `
                <div class="tip-label">${d.model}</div>
                <div style="margin-top:4px; color: ${color}">
                    ${d.category}/${d.promptName}<br>
                    TTFT: ${d.ttft.toFixed(1)}ms<br>
                    Gen: ${d.genSpeed.toFixed(1)} tok/s<br>
                    Output: ${d.outputTokens} tokens
                </div>
            `, event);
            dot.attr('r', sizeScale(d.outputTokens) + 3);
        }).on('mouseleave', () => {
            hideTooltip(tip);
            dot.attr('r', sizeScale(d.outputTokens));
        });
    });

    // Legend
    const models = [...new Set(points.map(p => p.model))];
    const legend = svg.append('g')
        .attr('transform', `translate(${margin.left + 10}, ${margin.top + 10})`);

    models.forEach((model, i) => {
        const color = modelColors[model] || CHART_COLORS[i];
        legend.append('circle')
            .attr('cx', 0).attr('cy', i * 20)
            .attr('r', 5)
            .attr('fill', color);
        legend.append('text')
            .attr('x', 12).attr('y', i * 20 + 1)
            .attr('dominant-baseline', 'central')
            .attr('fill', color)
            .attr('font-family', 'monospace')
            .attr('font-size', '11px')
            .text(model);
    });
}

// ============================
// 5. TIMELINE SPARKLINES
// ============================
function renderTimeline(containerId, allRuns, metric, modelColors) {
    const container = document.getElementById(containerId);
    container.innerHTML = '';

    if (allRuns.length < 2) {
        container.innerHTML = '<p style="color: rgba(255,255,255,0.3); text-align:center; padding:40px;">Need 2+ benchmark runs to show timeline</p>';
        return;
    }

    // Group by model across runs
    const models = new Set();
    allRuns.forEach(run => run.results.forEach(r => models.add(r.model)));
    const modelList = [...models];

    const margin = { top: 20, right: 20, bottom: 30, left: 100 };
    const sparkHeight = 50;
    const sparkGap = 16;
    const width = container.clientWidth - margin.left - margin.right;
    const height = modelList.length * (sparkHeight + sparkGap);

    const svg = d3.select(`#${containerId}`)
        .append('svg')
        .attr('width', width + margin.left + margin.right)
        .attr('height', height + margin.top + margin.bottom);

    const g = svg.append('g')
        .attr('transform', `translate(${margin.left},${margin.top})`);

    const x = d3.scaleLinear().domain([0, allRuns.length - 1]).range([0, width]);

    modelList.forEach((model, mi) => {
        const color = modelColors[model] || CHART_COLORS[mi];
        const yOffset = mi * (sparkHeight + sparkGap);

        // Gather values per run
        const values = allRuns.map(run => {
            const rows = run.results.filter(r => r.model === model);
            if (rows.length === 0) return null;
            const avg = rows.reduce((s, r) => s + (r.stats[metric]?.mean || 0), 0) / rows.length;
            return avg;
        });

        const validValues = values.filter(v => v !== null);
        if (validValues.length === 0) return;

        const yScale = d3.scaleLinear()
            .domain([d3.min(validValues) * 0.9, d3.max(validValues) * 1.1])
            .range([sparkHeight, 0]);

        // Label
        g.append('text')
            .attr('x', -10)
            .attr('y', yOffset + sparkHeight / 2)
            .attr('text-anchor', 'end')
            .attr('dominant-baseline', 'central')
            .attr('fill', color)
            .attr('font-family', 'monospace')
            .attr('font-size', '11px')
            .attr('font-weight', '600')
            .text(model);

        // Background
        g.append('rect')
            .attr('x', 0).attr('y', yOffset)
            .attr('width', width).attr('height', sparkHeight)
            .attr('fill', 'rgba(255,255,255,0.02)')
            .attr('rx', 4);

        // Line
        const line = d3.line()
            .defined((_d, i) => values[i] !== null)
            .x((_d, i) => x(i))
            .y(d => yScale(d))
            .curve(d3.curveMonotoneX);

        g.append('path')
            .datum(validValues)
            .attr('fill', 'none')
            .attr('stroke', color)
            .attr('stroke-width', 2)
            .attr('transform', `translate(0,${yOffset})`)
            .style('filter', `drop-shadow(0 0 4px ${color}50)`)
            .attr('d', line);

        // Dots
        validValues.forEach((v, i) => {
            g.append('circle')
                .attr('cx', x(i))
                .attr('cy', yOffset + yScale(v))
                .attr('r', 3)
                .attr('fill', color)
                .style('filter', `drop-shadow(0 0 3px ${color})`);
        });
    });
}
