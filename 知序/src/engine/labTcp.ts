export type TcpLoss = 'timeout' | 'triple'

export interface TcpConfig {
  ssthresh: number
  cwnd: number
  lossRound: number
  lossType: TcpLoss
  rounds: number
}

export interface TcpPoint {
  round: number
  cwnd: number
  ssthresh: number
  phase: string
  event?: string
}

export interface TcpResult {
  points: TcpPoint[]
  peak: number
  avg: number
  recoveryRounds: number
  totalPackets: number
  throughputMbps: number
  ssthreshBefore: number
  ssthreshAfter: number
}

export function simulateTcp(cfg: TcpConfig): TcpResult {
  let cwnd = cfg.cwnd
  let ssthresh = cfg.ssthresh
  let preLoss = 0
  let ssthreshBefore = cfg.ssthresh
  let ssthreshAfter = cfg.ssthresh
  const points: TcpPoint[] = [{ round: 0, cwnd, ssthresh, phase: '慢启动' }]

  for (let r = 1; r <= cfg.rounds; r++) {
    if (cwnd < ssthresh) cwnd = cwnd * 2
    else cwnd += 1

    let event = ''
    if (r === cfg.lossRound) {
      preLoss = cwnd
      ssthreshBefore = ssthresh
      ssthresh = Math.max(2, Math.floor(cwnd / 2))
      ssthreshAfter = ssthresh
      if (cfg.lossType === 'timeout') {
        cwnd = 1
        event = '超时重传：ssthresh 减半，cwnd 回到 1'
      } else {
        cwnd = ssthresh
        event = '3 个重复 ACK：快速重传 + 快速恢复'
      }
    }

    const phase = r === cfg.lossRound
      ? (cfg.lossType === 'timeout' ? '超时恢复' : '快速恢复')
      : (cwnd < ssthresh ? '慢启动' : '拥塞避免')

    points.push({ round: r, cwnd, ssthresh, phase, event: event || undefined })
  }

  let recoveryRounds = -1
  if (preLoss > 0) {
    const recovered = points.find(p => p.round > cfg.lossRound && p.cwnd >= preLoss)
    if (recovered) recoveryRounds = recovered.round - cfg.lossRound
  }

  const dataPoints = points.slice(1)
  const totalPackets = dataPoints.reduce((s, p) => s + p.cwnd, 0)
  const avg = totalPackets / Math.max(1, dataPoints.length)
  const peak = Math.max(...points.map(p => p.cwnd))
  const rtt = 0.04
  const throughputMbps = (totalPackets * 1500 * 8) / (Math.max(1, dataPoints.length) * rtt) / 1e6

  return {
    points,
    peak,
    avg,
    recoveryRounds,
    totalPackets,
    throughputMbps,
    ssthreshBefore,
    ssthreshAfter
  }
}
