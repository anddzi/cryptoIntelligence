"use client";

/**
 * Candlestick + volume + EMA overlays via TradingView Lightweight Charts.
 * EMA overlays are recomputed client-side for display; canonical values for
 * scoring always come from the backend Technical Analysis Engine.
 */
import { createChart, ColorType, type IChartApi, type UTCTimestamp } from "lightweight-charts";
import { useEffect, useRef } from "react";
import type { CandleSeries } from "@/lib/types";

function emaSeries(values: { time: UTCTimestamp; value: number }[], span: number) {
  const k = 2 / (span + 1);
  let prev: number | null = null;
  return values.map((point) => {
    prev = prev === null ? point.value : point.value * k + prev * (1 - k);
    return { time: point.time, value: prev };
  });
}

const EMA_STYLES: { span: number; color: string }[] = [
  { span: 20, color: "#2557e8" },
  { span: 50, color: "#f59e0b" },
  { span: 200, color: "#a78bfa" },
];

export function CandleChart({
  data,
  supports,
  resistances,
}: {
  data: CandleSeries;
  supports?: number[];
  resistances?: number[];
}) {
  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);

  useEffect(() => {
    const container = containerRef.current;
    if (!container || data.candles.length === 0) return;

    const chart = createChart(container, {
      height: 420,
      layout: {
        background: { type: ColorType.Solid, color: "transparent" },
        textColor: "#64748d",
      },
      grid: {
        vertLines: { color: "rgba(100,116,141,0.14)" },
        horzLines: { color: "rgba(100,116,141,0.14)" },
      },
      timeScale: { borderColor: "rgba(100,116,141,0.25)", timeVisible: true },
      rightPriceScale: { borderColor: "rgba(100,116,141,0.25)" },
    });
    chartRef.current = chart;

    const candles = data.candles.map((candle) => ({
      time: Math.floor(new Date(candle.timestamp).getTime() / 1000) as UTCTimestamp,
      open: candle.open,
      high: candle.high,
      low: candle.low,
      close: candle.close,
    }));

    const candleSeries = chart.addCandlestickSeries({
      upColor: "#059669",
      downColor: "#dc2626",
      borderVisible: false,
      wickUpColor: "#059669",
      wickDownColor: "#dc2626",
    });
    candleSeries.setData(candles);

    const volumeSeries = chart.addHistogramSeries({
      priceFormat: { type: "volume" },
      priceScaleId: "volume",
    });
    chart.priceScale("volume").applyOptions({
      scaleMargins: { top: 0.82, bottom: 0 },
    });
    volumeSeries.setData(
      data.candles.map((candle, index) => ({
        time: candles[index].time,
        value: candle.volume ?? 0,
        color: candle.close >= candle.open ? "#05966933" : "#dc262633",
      })),
    );

    const closes = candles.map((candle) => ({ time: candle.time, value: candle.close }));
    for (const { span, color } of EMA_STYLES) {
      if (candles.length < span) continue;
      const line = chart.addLineSeries({
        color,
        lineWidth: 1,
        priceLineVisible: false,
        lastValueVisible: false,
      });
      line.setData(emaSeries(closes, span));
    }

    for (const level of supports ?? []) {
      candleSeries.createPriceLine({
        price: level,
        color: "#05966999",
        lineStyle: 2,
        lineWidth: 1,
        title: "S",
      });
    }
    for (const level of resistances ?? []) {
      candleSeries.createPriceLine({
        price: level,
        color: "#dc262699",
        lineStyle: 2,
        lineWidth: 1,
        title: "R",
      });
    }

    chart.timeScale().fitContent();

    const observer = new ResizeObserver(() => {
      chart.applyOptions({ width: container.clientWidth });
    });
    observer.observe(container);

    return () => {
      observer.disconnect();
      chart.remove();
      chartRef.current = null;
    };
  }, [data, supports, resistances]);

  if (data.candles.length === 0) {
    return (
      <p className="py-12 text-center text-sm text-ink-muted">
        No candles stored for this timeframe yet.
      </p>
    );
  }
  return (
    <div>
      <div ref={containerRef} className="w-full" />
      <div className="mt-2 flex gap-4 text-[11px] text-ink-muted">
        <span><span className="text-brand">—</span> EMA 20</span>
        <span><span className="text-amber-500">—</span> EMA 50</span>
        <span><span className="text-violet-400">—</span> EMA 200</span>
        <span><span className="text-emerald-500">┄</span> support</span>
        <span><span className="text-red-500">┄</span> resistance</span>
      </div>
    </div>
  );
}
