import * as echarts from 'echarts'
import type { EChartsOption } from 'echarts'
import { onMounted, onUnmounted, watch, type Ref } from 'vue'

export const chartTooltip = {
  backgroundColor: 'rgba(8, 15, 28, 0.96)',
  borderColor: 'rgba(122, 190, 255, 0.22)',
  borderWidth: 1,
  padding: [8, 12],
  textStyle: { color: '#e9f2ff', fontSize: 11 },
  extraCssText: 'border-radius:10px;box-shadow:0 12px 40px rgba(0,0,0,.5);'
}

export const axisLabel = { color: '#607394', fontSize: 10 }
export const axisLine = { lineStyle: { color: 'rgba(122,170,255,0.14)' } }
export const splitLine = { lineStyle: { color: 'rgba(122,170,255,0.07)' } }

export function useEChart(
  elRef: Ref<HTMLElement | undefined>,
  build: () => EChartsOption,
  sources?: () => unknown
) {
  let chart: echarts.ECharts | null = null
  let ro: ResizeObserver | null = null

  const render = () => {
    if (!elRef.value) return
    if (!chart) chart = echarts.init(elRef.value)
    chart.setOption(build(), true)
    chart.resize()
  }

  onMounted(() => {
    render()
    if (elRef.value) {
      ro = new ResizeObserver(() => chart?.resize())
      ro.observe(elRef.value)
    }
  })

  onUnmounted(() => {
    ro?.disconnect()
    chart?.dispose()
    chart = null
  })

  if (sources) watch(sources, () => render(), { deep: true })

  return { render, getChart: () => chart }
}
