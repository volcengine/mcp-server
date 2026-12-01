import React from 'react';
import { Alert } from '@arco-design/web-react';
import { QualificationForm } from './qualification.jsx';
import { SignatureForm } from './signature.jsx';
import { TrafficForm } from './traffic.jsx';
import { BatchForm } from './batch.jsx';
import { ServiceForm } from './service.jsx';
import { AllServiceForm } from './all-service.jsx';
import { TemplateForm } from './template.jsx';
import { OverseasTemplateForm } from './overseas-template.jsx';
import { Receipt } from './common.jsx';

const forms = {
  qualification: QualificationForm, signature: SignatureForm, traffic: TrafficForm,
  batch: BatchForm, service: ServiceForm, template: TemplateForm,
  overseas_template: OverseasTemplateForm,
};

export function SmsApp({ client, toolResult, ready, supported, error }) {
  if (error) return <div className="sms-boot"><Alert type="warning" content={error} /></div>;
  if (!ready) return <div className="sms-boot">正在连接短信表单…</div>;
  if (!supported) return <div className="sms-boot"><Alert type="warning" content="当前客户端不支持表单操作，请使用支持 MCP Apps 的客户端或短信控制台。已提交的操作不要重复提交。" /></div>;
  const initial = toolResult?.structuredContent;
  const prefill = toolResult?._meta?.['sms/form']?.prefill;
  const Form = initial?.form === 'service' && prefill?.product === 'all' ? AllServiceForm : forms[initial?.form];
  if (!Form) return <div className="sms-boot">请从对话中打开短信业务表单。</div>;
  // 历史结果只展示收据；不能因为 iframe 重建而再次执行申请或创建任务。
  if (initial.mode !== 'input') return <div className="sms-app"><Receipt title="此操作已返回结果"
    id={typeof initial.result === 'number' ? initial.result : initial.result?.applyId ?? initial.result?.taskId}>
    <p>请使用状态查询核对审核、任务和发送结果；恢复页面不会重新提交。</p>
  </Receipt></div>;
  const formKey = initial.form === 'service' ? `${initial.form}:${['sms_intl', 'all'].includes(prefill?.product) ? prefill.product : 'sms'}` : initial.form;
  return <div className="sms-app"><Form key={formKey} client={client} prefill={prefill} initialTask={toolResult._meta?.['sms/form']?.task} /></div>;
}
