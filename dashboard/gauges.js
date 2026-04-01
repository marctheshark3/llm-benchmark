/**
 * Animated Speedometer Gauge Widgets
 * Canvas-based gauges with neon glow effects
 */

class SpeedGauge {
    constructor(container, options = {}) {
        this.canvas = document.createElement('canvas');
        this.canvas.width = (options.size || 220) * 2;  // 2x for retina
        this.canvas.height = (options.size || 220) * 2;
        this.canvas.style.width = (options.size || 220) + 'px';
        this.canvas.style.height = (options.size || 220) + 'px';
        this.ctx = this.canvas.getContext('2d');
        container.appendChild(this.canvas);

        this.size = options.size || 220;
        this.maxValue = options.maxValue || 100;
        this.color = options.color || '#00f0ff';
        this.label = options.label || 'tok/s';
        this.currentValue = 0;
        this.targetValue = 0;
        this.animationId = null;
    }

    animateTo(value) {
        this.targetValue = Math.min(value, this.maxValue);
        if (this.animationId) cancelAnimationFrame(this.animationId);
        this._animate();
    }

    _animate() {
        const diff = this.targetValue - this.currentValue;
        if (Math.abs(diff) < 0.1) {
            this.currentValue = this.targetValue;
            this._draw();
            return;
        }
        this.currentValue += diff * 0.06;
        this._draw();
        this.animationId = requestAnimationFrame(() => this._animate());
    }

    _draw() {
        const ctx = this.ctx;
        const s = this.size * 2;  // retina scale
        const cx = s / 2;
        const cy = s / 2 + 10;
        const r = s * 0.38;

        ctx.clearRect(0, 0, s, s);

        // Arc params: from 220deg to -40deg (bottom-left to bottom-right)
        const startAngle = (220 * Math.PI) / 180;
        const endAngle = (-40 * Math.PI) / 180;
        const totalSweep = startAngle - endAngle;
        const valueAngle = startAngle - (this.currentValue / this.maxValue) * totalSweep;

        // Background arc (track)
        ctx.beginPath();
        ctx.arc(cx, cy, r, endAngle, startAngle, false);
        ctx.lineWidth = 16;
        ctx.strokeStyle = 'rgba(255,255,255,0.05)';
        ctx.lineCap = 'round';
        ctx.stroke();

        // Tick marks
        const numTicks = 10;
        for (let i = 0; i <= numTicks; i++) {
            const frac = i / numTicks;
            const angle = startAngle - frac * totalSweep;
            const innerR = r - 20;
            const outerR = r + 8;

            ctx.beginPath();
            ctx.moveTo(cx + innerR * Math.cos(angle), cy - innerR * Math.sin(angle));
            ctx.lineTo(cx + outerR * Math.cos(angle), cy - outerR * Math.sin(angle));
            ctx.lineWidth = i % 5 === 0 ? 3 : 1;
            ctx.strokeStyle = `rgba(255,255,255,${i % 5 === 0 ? 0.3 : 0.1})`;
            ctx.stroke();

            // Tick labels for major ticks
            if (i % 5 === 0 || i === numTicks) {
                const labelR = r + 24;
                const val = Math.round((i / numTicks) * this.maxValue);
                ctx.font = `${20}px monospace`;
                ctx.fillStyle = 'rgba(255,255,255,0.3)';
                ctx.textAlign = 'center';
                ctx.textBaseline = 'middle';
                ctx.fillText(val, cx + labelR * Math.cos(angle), cy - labelR * Math.sin(angle));
            }
        }

        // Colored arc (value) with glow
        if (this.currentValue > 0) {
            // Glow layer
            ctx.save();
            ctx.shadowColor = this.color;
            ctx.shadowBlur = 25;
            ctx.beginPath();
            ctx.arc(cx, cy, r, startAngle, valueAngle, true);
            ctx.lineWidth = 16;
            ctx.strokeStyle = this.color;
            ctx.lineCap = 'round';
            ctx.stroke();
            ctx.restore();

            // Solid layer on top
            ctx.beginPath();
            ctx.arc(cx, cy, r, startAngle, valueAngle, true);
            ctx.lineWidth = 12;
            const gradient = ctx.createLinearGradient(
                cx + r * Math.cos(startAngle), cy - r * Math.sin(startAngle),
                cx + r * Math.cos(valueAngle), cy - r * Math.sin(valueAngle)
            );
            gradient.addColorStop(0, this.color + '88');
            gradient.addColorStop(1, this.color);
            ctx.strokeStyle = gradient;
            ctx.lineCap = 'round';
            ctx.stroke();
        }

        // Needle
        const needleAngle = startAngle - (this.currentValue / this.maxValue) * totalSweep;
        const needleLen = r - 30;
        const needleX = cx + needleLen * Math.cos(needleAngle);
        const needleY = cy - needleLen * Math.sin(needleAngle);

        // Needle glow
        ctx.save();
        ctx.shadowColor = this.color;
        ctx.shadowBlur = 15;
        ctx.beginPath();
        ctx.moveTo(cx, cy);
        ctx.lineTo(needleX, needleY);
        ctx.lineWidth = 4;
        ctx.strokeStyle = this.color;
        ctx.lineCap = 'round';
        ctx.stroke();
        ctx.restore();

        // Needle dot center
        ctx.beginPath();
        ctx.arc(cx, cy, 10, 0, Math.PI * 2);
        ctx.fillStyle = this.color;
        ctx.shadowColor = this.color;
        ctx.shadowBlur = 20;
        ctx.fill();
        ctx.shadowBlur = 0;

        // Digital readout
        ctx.font = `bold ${48}px monospace`;
        ctx.fillStyle = this.color;
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.shadowColor = this.color;
        ctx.shadowBlur = 15;
        ctx.fillText(this.currentValue.toFixed(1), cx, cy + r * 0.55);
        ctx.shadowBlur = 0;

        // Label
        ctx.font = `${18}px monospace`;
        ctx.fillStyle = 'rgba(255,255,255,0.4)';
        ctx.fillText(this.label, cx, cy + r * 0.55 + 30);
    }

    destroy() {
        if (this.animationId) cancelAnimationFrame(this.animationId);
        this.canvas.remove();
    }
}

/**
 * Create gauge cards for all models
 */
function createGauges(container, modelsData, metric, modelColors) {
    container.innerHTML = '';

    const metricLabels = {
        generation_tps: 'gen tok/s',
        prefill_tps: 'prefill tok/s',
        overall_tps: 'overall tok/s',
        ttft_ms: 'TTFT ms',
        total_latency_ms: 'latency ms',
    };

    // Find max value for consistent scale
    let maxVal = 0;
    for (const model of Object.keys(modelsData)) {
        const val = modelsData[model].value;
        if (val > maxVal) maxVal = val;
    }
    maxVal = Math.ceil(maxVal * 1.25 / 10) * 10 || 100;

    const gauges = [];

    for (const [model, data] of Object.entries(modelsData)) {
        const card = document.createElement('div');
        card.className = 'gauge-card glass-panel';

        const canvasWrap = document.createElement('div');
        card.appendChild(canvasWrap);

        const gauge = new SpeedGauge(canvasWrap, {
            size: 220,
            maxValue: maxVal,
            color: modelColors[model] || '#00f0ff',
            label: metricLabels[metric] || 'tok/s',
        });

        const nameEl = document.createElement('div');
        nameEl.className = 'gauge-model-name';
        nameEl.style.color = modelColors[model] || '#00f0ff';
        nameEl.textContent = model;
        card.appendChild(nameEl);

        if (data.size) {
            const sizeEl = document.createElement('div');
            sizeEl.className = 'gauge-model-size';
            sizeEl.textContent = data.size;
            card.appendChild(sizeEl);
        }

        container.appendChild(card);

        // Animate with a slight stagger
        setTimeout(() => gauge.animateTo(data.value), 200 + gauges.length * 150);
        gauges.push(gauge);
    }

    return gauges;
}
