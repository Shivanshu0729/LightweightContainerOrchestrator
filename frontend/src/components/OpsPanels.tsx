import { Activity, AlertTriangle, CheckCircle2, Clock3, Play, RotateCw, Server, Terminal } from 'lucide-react';
import type { Deployment, MonitoringSnapshot, RecoveryEvent } from '../types';

interface OpsPanelsProps {
  deployments: Deployment[];
  monitoring: MonitoringSnapshot | null;
  recoveryEvents: RecoveryEvent[];
  isStartingDeployment: boolean;
  error: string | null;
  onRunDeployment: (action: 'deploy' | 'restart') => void;
}

const dateLabel = (value: string | null | undefined) =>
  value ? new Date(value).toLocaleString() : 'Not available';

const statusClass = (status: string) => {
  if (status === 'UP' || status === 'succeeded') return 'text-emerald-300 bg-emerald-950/60 border-emerald-800/50';
  if (status === 'WARNING' || status === 'running' || status === 'queued') return 'text-amber-300 bg-amber-950/50 border-amber-800/50';
  if (status === 'DOWN' || status === 'failed') return 'text-rose-300 bg-rose-950/50 border-rose-800/50';
  return 'text-slate-300 bg-slate-800 border-slate-700';
};

const StatusPill: React.FC<{ status: string }> = ({ status }) => (
  <span className={`inline-flex rounded-full border px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide ${statusClass(status)}`}>
    {status}
  </span>
);

export const OpsPanels: React.FC<OpsPanelsProps> = ({
  deployments,
  monitoring,
  recoveryEvents,
  isStartingDeployment,
  error,
  onRunDeployment,
}) => {
  const latest = deployments[0];
  const deploymentBusy = isStartingDeployment || latest?.status === 'queued' || latest?.status === 'running';

  return (
    <section className="space-y-4">
      <div>
        <p className="text-[10px] font-bold uppercase tracking-[0.26em] text-[#d98262]">Operations</p>
        <h2 className="mt-2 text-2xl font-bold tracking-tight text-[#fff4e9]">Deployment & service monitoring</h2>
        <p className="mt-1 text-sm text-[#bfa8ae]">Live Ansible execution, Nagios checks, and configured recovery history.</p>
      </div>

      {error && (
        <div role="alert" className="rounded-xl border border-rose-500/30 bg-rose-950/50 px-4 py-3 text-sm text-rose-200">
          {error}
        </div>
      )}

      <div className="grid gap-4 xl:grid-cols-2">
        <article className="rounded-2xl border border-[#80606a]/45 bg-[#241a29]/80 p-5 shadow-xl shadow-black/10">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="flex items-center gap-3">
              <div className="rounded-xl border border-[#d98262]/30 bg-[#3a2637] p-2 text-[#f0b37c]"><Terminal className="h-5 w-5" /></div>
              <div>
                <h3 className="font-bold text-[#fff4e9]">Ansible deployment</h3>
                <p className="text-xs text-[#bfa8ae]">Fixed playbooks run through the isolated Ansible runner.</p>
              </div>
            </div>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={deploymentBusy}
                onClick={() => onRunDeployment('deploy')}
                className="inline-flex items-center gap-1.5 rounded-lg bg-[#d98262] px-3 py-2 text-xs font-bold text-[#241525] hover:bg-[#eea076] disabled:opacity-50"
              >
                <Play className="h-3.5 w-3.5" /> Deploy
              </button>
              <button
                type="button"
                disabled={deploymentBusy}
                onClick={() => onRunDeployment('restart')}
                className="inline-flex items-center gap-1.5 rounded-lg border border-[#80606a]/60 px-3 py-2 text-xs font-semibold text-[#e8d4d0] hover:bg-[#3a2637] disabled:opacity-50"
              >
                <RotateCw className="h-3.5 w-3.5" /> Restart services
              </button>
            </div>
          </div>

          <div className="mt-4 grid grid-cols-2 gap-3 text-xs">
            <div className="rounded-lg border border-[#80606a]/30 bg-[#17121d]/60 p-3">
              <span className="text-[#9e858f]">Latest status</span>
              <div className="mt-1">{latest ? <StatusPill status={latest.status} /> : <span className="text-[#bfa8ae]">No deployment yet</span>}</div>
            </div>
            <div className="rounded-lg border border-[#80606a]/30 bg-[#17121d]/60 p-3">
              <span className="text-[#9e858f]">Last triggered</span>
              <p className="mt-1 text-[#e8d4d0]">{dateLabel(latest?.created_at)}</p>
            </div>
          </div>

          {latest && (
            <div className="mt-3">
              <div className="mb-1 flex items-center justify-between text-[11px] text-[#bfa8ae]">
                <span>{latest.action} · {latest.id.slice(0, 8)}</span>
                {latest.finished_at && <span>{dateLabel(latest.finished_at)}</span>}
              </div>
              {latest.error && <p className="mb-2 text-xs text-rose-300">{latest.error}</p>}
              <pre className="max-h-44 overflow-auto whitespace-pre-wrap rounded-lg border border-[#80606a]/30 bg-[#17121d] p-3 font-mono text-[11px] leading-5 text-[#d8c6c6]">
                {latest.logs || 'Waiting for Ansible output…'}
              </pre>
            </div>
          )}

          <div className="mt-3 border-t border-[#80606a]/25 pt-3">
            <p className="mb-2 text-[10px] font-bold uppercase tracking-wider text-[#9e858f]">Deployment history</p>
            <div className="space-y-2">
              {deployments.slice(0, 5).map((deployment) => (
                <div key={deployment.id} className="flex items-center justify-between gap-3 text-xs">
                  <span className="truncate text-[#d8c6c6]">{deployment.action} · {dateLabel(deployment.created_at)}</span>
                  <StatusPill status={deployment.status} />
                </div>
              ))}
              {deployments.length === 0 && <p className="text-xs text-[#9e858f]">No deployment history recorded.</p>}
            </div>
          </div>
        </article>

        <article className="rounded-2xl border border-[#80606a]/45 bg-[#241a29]/80 p-5 shadow-xl shadow-black/10">
          <div className="flex items-center gap-3">
            <div className="rounded-xl border border-[#6aa895]/30 bg-[#233c3b] p-2 text-[#9bd4c0]"><Activity className="h-5 w-5" /></div>
            <div>
              <h3 className="font-bold text-[#fff4e9]">Nagios Core monitoring</h3>
              <p className="text-xs text-[#bfa8ae]">Status is read from Nagios Core’s status data, never simulated.</p>
            </div>
          </div>

          {!monitoring?.available ? (
            <div className="mt-4 rounded-lg border border-amber-600/30 bg-amber-950/30 p-3 text-sm text-amber-200">
              <div className="flex items-center gap-2 font-semibold"><AlertTriangle className="h-4 w-4" /> Monitoring data unavailable</div>
              <p className="mt-1 text-xs">{monitoring?.detail || 'Nagios has not returned status data.'}</p>
            </div>
          ) : (
            <>
              <div className="mt-4 flex items-center justify-between text-xs text-[#bfa8ae]">
                <span>Last read: {dateLabel(monitoring.checked_at)}</span>
                <span>{monitoring.services.length} monitored service(s)</span>
              </div>
              <div className="mt-3 overflow-x-auto rounded-lg border border-[#80606a]/30">
                <table className="w-full text-left text-xs">
                  <thead className="bg-[#17121d] text-[10px] uppercase tracking-wider text-[#9e858f]">
                    <tr><th className="p-2.5">Service</th><th className="p-2.5">Status / response</th><th className="p-2.5">Last check</th></tr>
                  </thead>
                  <tbody className="divide-y divide-[#80606a]/25">
                    {monitoring.services.map((service) => (
                      <tr key={service.service_key}>
                        <td className="p-2.5 text-[#e8d4d0]">{service.service_description}<span className="block text-[10px] text-[#9e858f]">{service.host_name}</span></td>
                        <td className="max-w-56 p-2.5"><StatusPill status={service.status} /><span className="mt-1 block break-words text-[#bfa8ae]">{service.response || 'No plugin output'}</span></td>
                        <td className="whitespace-nowrap p-2.5 text-[#bfa8ae]">{dateLabel(service.last_check)}</td>
                      </tr>
                    ))}
                    {monitoring.services.length === 0 && <tr><td className="p-3 text-[#9e858f]" colSpan={3}>Nagios is reachable but has no service checks yet.</td></tr>}
                  </tbody>
                </table>
              </div>
            </>
          )}

          <div className="mt-4 border-t border-[#80606a]/25 pt-3">
            <p className="mb-2 flex items-center gap-2 text-[10px] font-bold uppercase tracking-wider text-[#9e858f]"><AlertTriangle className="h-3.5 w-3.5" /> Active alerts ({monitoring?.available ? monitoring.alerts.length : '—'})</p>
            {monitoring?.available && monitoring.alerts.length > 0 ? (
              <div className="space-y-2">
                {monitoring.alerts.slice(0, 5).map((alert) => (
                  <div key={alert.id} className="flex items-start justify-between gap-3 rounded-lg border border-rose-500/20 bg-rose-950/20 p-2.5 text-xs">
                    <div><p className="font-semibold text-rose-200">{alert.service_key}</p><p className="mt-0.5 text-rose-200/70">{alert.details}</p></div><StatusPill status={alert.status} />
                  </div>
                ))}
              </div>
            ) : <p className="text-xs text-[#9e858f]">{monitoring?.available ? 'No active Nagios alerts.' : 'Unavailable until Nagios status data is readable.'}</p>}
          </div>

          <div className="mt-4 border-t border-[#80606a]/25 pt-3">
            <p className="mb-2 text-[10px] font-bold uppercase tracking-wider text-[#9e858f]">Monitoring history</p>
            {monitoring && monitoring.history.length > 0 ? (
              <div className="space-y-2">
                {monitoring.history.slice(0, 5).map((check) => (
                  <div key={check.id} className="flex items-start justify-between gap-3 text-xs">
                    <span className="text-[#d8c6c6]">{check.service_key}<span className="block text-[10px] text-[#9e858f]">{check.response}</span></span>
                    <span className="shrink-0 text-right"><StatusPill status={check.status} /><span className="mt-1 block text-[10px] text-[#9e858f]">{dateLabel(check.last_check)}</span></span>
                  </div>
                ))}
              </div>
            ) : <p className="text-xs text-[#9e858f]">{monitoring?.available ? 'No completed Nagios checks recorded yet.' : monitoring?.detail || 'History is unavailable until Nagios status data is readable.'}</p>}
          </div>
        </article>
      </div>

      <article className="rounded-2xl border border-[#80606a]/45 bg-[#241a29]/80 p-5 shadow-xl shadow-black/10">
        <div className="flex items-center gap-3">
          <div className="rounded-xl border border-[#986d9b]/35 bg-[#35233e] p-2 text-[#d9a7c7]"><Server className="h-5 w-5" /></div>
          <div>
            <h3 className="font-bold text-[#fff4e9]">Nagios-triggered recovery</h3>
            <p className="text-xs text-[#bfa8ae]">Only explicitly mapped managed containers are eligible for controlled restarts.</p>
          </div>
        </div>
        <div className="mt-4 overflow-x-auto rounded-lg border border-[#80606a]/30">
          <table className="w-full text-left text-xs">
            <thead className="bg-[#17121d] text-[10px] uppercase tracking-wider text-[#9e858f]">
              <tr><th className="p-2.5">Service</th><th className="p-2.5">Container</th><th className="p-2.5">Result</th><th className="p-2.5">Details</th><th className="p-2.5">Time</th></tr>
            </thead>
            <tbody className="divide-y divide-[#80606a]/25">
              {recoveryEvents.slice(0, 10).map((event) => (
                <tr key={event.id}>
                  <td className="p-2.5 text-[#e8d4d0]">{event.service_key}</td>
                  <td className="p-2.5 text-[#d8c6c6]">{event.container_name}</td>
                  <td className="p-2.5"><StatusPill status={event.status} /></td>
                  <td className="max-w-md p-2.5 text-[#bfa8ae]">{event.details || '—'}</td>
                  <td className="whitespace-nowrap p-2.5 text-[#bfa8ae]">{dateLabel(event.timestamp)}</td>
                </tr>
              ))}
              {recoveryEvents.length === 0 && (
                <tr><td className="p-3 text-[#9e858f]" colSpan={5}><Clock3 className="mr-1 inline h-3.5 w-3.5" />No Nagios recovery events recorded.</td></tr>
              )}
            </tbody>
          </table>
        </div>
        <div className="mt-3 flex items-center gap-2 text-[11px] text-[#9e858f]">
          <CheckCircle2 className="h-3.5 w-3.5" /> Recovery requires an explicit NAGIOS_RECOVERY_MAP entry and a registered container set to desired state running.
        </div>
      </article>
    </section>
  );
};
