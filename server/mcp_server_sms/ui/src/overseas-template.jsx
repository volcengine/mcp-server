import React, { useEffect, useRef, useState } from 'react';
import { Alert, Button, Result } from '@arco-design/web-react';
import { Feedback, useOperation } from './common.jsx';
import { OperationError, page, withPrefilledOptions } from './client.js';
import { messageGroupSchema, overseasTemplatePreviewSchema } from './contracts.js';
import { templateVariables } from './template-variables.js';
import { OverseasTemplateFields, overseasChannels } from './overseas-template-fields.jsx';
import './styles/overseas-template.css';

const templateStatusLabels = { 0: '审核中', 1: '审核中', 2: '审核未通过', 3: '审核通过', 4: '已关闭', 5: '免审' };

export function overseasTemplatePayload(values) {
  if (!values.subAccount) throw new OperationError('请选择消息组。', { field: 'subAccount' });
  if (!values.name) throw new OperationError('请填写模版名称。', { field: 'name' });
  if (values.name.length > 50) throw new OperationError('模版名称最多 50 字符。', { field: 'name' });
  // 保留已有 MCP 接口的字节约束，不未经确认放宽后端限制。
  if (new TextEncoder().encode(values.name).length > 100) {
    throw new OperationError('模版名称不能超过 100 个字节。', { field: 'name' });
  }
  if ((values.desc?.length ?? 0) > 300) throw new OperationError('模版用途最多 300 字符。', { field: 'desc' });
  if (!overseasChannels.some(({ value }) => value === values.channelType)) {
    throw new OperationError('请选择国际模版类型。', { field: 'channelType' });
  }
  if (!values.content) throw new OperationError('请填写模版内容。', { field: 'content' });
  try {
    if (templateVariables(values.content).includes('volc_sms_url_token')) {
      throw new OperationError('不能使用变量名"volc_sms_url_token"，请修改变量名。');
    }
  } catch (cause) {
    if (cause instanceof OperationError) cause.field = 'content';
    throw cause;
  }
  return { subAccount: values.subAccount, name: values.name, channelType: values.channelType,
    content: values.content, area: 'overseas', ...(values.desc ? { desc: values.desc } : {}) };
}

function sameValue(left, right) {
  if (left === right) return true;
  if (!left || !right || typeof left !== 'object' || typeof right !== 'object') return false;
  const keys = Object.keys(left).filter(key => left[key] !== undefined);
  const other = Object.keys(right).filter(key => right[key] !== undefined);
  return keys.length === other.length && keys.every(key => Object.hasOwn(right, key) && sameValue(left[key], right[key]));
}

export function checkedOverseasTemplatePreview(result, request) {
  if (!overseasTemplatePreviewSchema.safeParse(result).success) {
    throw new OperationError('国际模板核对结果不完整，请重新核对。');
  }
  if (!sameValue(request, result.request)) {
    throw new OperationError('国际模板核对结果与填写内容不一致，请重新核对。');
  }
  return result;
}

export function formatOverseasTemplateStatus(row, applyId) {
  const description = typeof row?.statusDescription === 'string' ? row.statusDescription.trim() : '';
  const code = row?.status ?? row?.reviewStatus;
  const label = description || (code !== undefined && code !== null ? (templateStatusLabels[code] ?? `状态 ${code}`) : '状态未知');
  const reason = typeof row?.reason === 'string' ? row.reason.trim() : '';
  let kind = '模板记录';
  if (row?.isOrder === false) kind = '正式模板';
  if (row?.isOrder === true) kind = applyId && row.id === applyId ? '本次申请单' : '申请单';
  return kind + ' ' + (reason ? `${label}（${reason}）` : label);
}

function nonEmptyId(value) {
  if (value === null || value === undefined) return undefined;
  const text = String(value).trim();
  return text || undefined;
}

export function OverseasTemplateForm({ client, prefill }) {
  const [values, setValues] = useState(() => ({ subAccount: prefill?.subAccount, name: prefill?.name ?? '',
    channelType: prefill?.channelType, desc: prefill?.desc ?? '', content: prefill?.content ?? '' }));
  const [groups, setGroups] = useState({ rows: [], total: 0, page: 0, failed: false });
  const [receipt, setReceipt] = useState(null);
  const [attempt, setAttempt] = useState(null);
  const [status, setStatus] = useState(null);
  const [fieldErrors, setFieldErrors] = useState({});
  const [cancelled, setCancelled] = useState(false);
  const form = useRef(null);
  const initialGroup = useRef(prefill?.subAccount);
  const live = useRef(true);
  const ended = useRef(false);
  const operation = useOperation();
  const lookup = useOperation();
  const currentGroup = initialGroup.current === values.subAccount && initialGroup.current && groups.rows.find(row => row.subAccountId === initialGroup.current && row.status !== 2);

  const update = (key, value) => {
    setFieldErrors(current => ({ ...current, [key]: undefined }));
    setValues(current => ({ ...current, [key]: value }));
  };
  const loadGroups = async (next = 1) => {
    try {
      const result = page(await client.query('GetSubAccountListForAgent', { pageIndex: next, pageSize: 100 }), messageGroupSchema);
      let rows = result.rows;
      if (next === 1 && initialGroup.current && !rows.some(row => row.subAccountId === initialGroup.current)) {
        const target = initialGroup.current;
        const match = page(await client.query('GetSubAccountListForAgent', { subAccount: target, pageIndex: 1, pageSize: 100 }),
          messageGroupSchema).rows.find(row => row.subAccountId === target);
        if (match) rows = withPrefilledOptions(rows, [match], 'subAccountId');
        else setFieldErrors(current => ({ ...current, subAccount: '预填消息组当前不可用，请重新选择。' }));
      }
      if (live.current && !ended.current) setGroups(current => ({ rows: next === 1 ? rows
        : withPrefilledOptions(current.rows, rows, 'subAccountId'), total: result.total, page: next, failed: false }));
    } catch (cause) {
      if (live.current && next === 1) setGroups(current => ({ ...current, failed: true }));
      throw cause;
    }
  };
  useEffect(() => {
    live.current = true;
    operation.run(() => loadGroups(1));
    return () => { live.current = false; };
  }, [client]);

  const showFieldError = cause => {
    setFieldErrors({ [cause.field]: cause.message });
    requestAnimationFrame(() => {
      const first = form.current?.querySelector(`[data-validation-field="${cause.field}"]`);
      first?.scrollIntoView?.({ block: 'center', behavior: 'smooth' });
      first?.querySelector('input, textarea, [tabindex]')?.focus();
    });
  };
  const submit = () => {
    if (operation.busy || operation.uncertain || ended.current || receipt) return;
    operation.clearError();
    let request;
    try {
      request = overseasTemplatePayload(values);
      const group = groups.rows.find(row => row.subAccountId === request.subAccount);
      if (!group || group.status === 2) {
        throw new OperationError(group?.status === 2 ? '消息组已禁用，无法新增模版。' : '消息组当前不可用，请重新选择。', { field: 'subAccount' });
      }
    } catch (cause) {
      if (cause instanceof OperationError && cause.field) { showFieldError(cause); return; }
      throw cause;
    }
    setFieldErrors({}); setStatus(null);
    return operation.run(async () => {
      let writeStarted = false;
      try {
        // 点击确定即授权所展示申请；必要确认票据在后台生成，不增加用户操作步骤。
        const checked = checkedOverseasTemplatePreview(await client.call('preview_overseas_template', { request }), request);
        if (!live.current || ended.current) return;
        writeStarted = true; setAttempt(request);
        const result = await client.call('submit_overseas_template', {
          request: checked.request, confirmation: checked.confirmation,
        }, { write: true, requireReceipt: true });
        const templateId = nonEmptyId(result?.templateId);
        const applyId = nonEmptyId(result?.applyId ?? result?.id);
        if (!templateId && !applyId && result?.status == null && result?.reviewStatus == null) {
          throw new OperationError('国际模板申请结果不完整，请查询国际模板列表核实。', { unknown: true, code: 'invalid_response' });
        }
        if (!live.current) return;
        setReceipt({ ...result, templateId, applyId, ...request });
        setAttempt(null);
        await client.report({ form: 'overseas_template', state: 'submitted',
          ...(templateId ? { templateId } : {}), ...(applyId ? { applyId } : {}), status: result?.status ?? result?.reviewStatus });
      } catch (cause) {
        const uncertain = writeStarted && (!(cause instanceof OperationError) || cause.unknown);
        if (live.current && !uncertain) setAttempt(null);
        if (cause instanceof OperationError && cause.unknown === uncertain) throw cause;
        throw new OperationError(cause instanceof Error ? cause.message : '操作未完成，请核对当前结果。', {
          code: cause?.code, requestId: cause?.requestId, httpStatus: cause?.httpStatus,
          backendResponse: cause?.backendResponse, unknown: uncertain,
        });
      }
    }, { mutation: true });
  };
  const cancel = () => operation.run(async () => {
    if (operation.uncertain || ended.current) return;
    ended.current = true; setCancelled(true);
    await client.report({ form: 'overseas_template', state: 'abandoned' });
  });
  const refreshStatus = () => lookup.run(async () => {
    const target = receipt ?? attempt;
    if (!target) return;
    const byId = receipt?.templateId;
    const found = await client.call('list_templates', { area: 'overseas', sub_accounts: [target.subAccount],
      ...(byId ? { template_id: byId, custom_only: true } : { name: target.name, channel_type: target.channelType, exact_name: true }) });
    if (!Array.isArray(found?.list) || !Number.isSafeInteger(found.matchedCount) || found.matchedCount < found.list.length
      || found.list.some(row => byId ? row?.templateId !== byId : row?.name !== target.name || row?.channelType !== target.channelType)) {
      throw new OperationError('模板查询结果与本次查询不一致。');
    }
    if (live.current) setStatus({ rows: found.list, matchedCount: found.matchedCount });
  });
  const feedback = <><Feedback operation={operation} /><Feedback operation={lookup} /></>;
  if (cancelled) return <main className="intl-template-page"><Result status="info" title="已取消创建" subTitle="本次未提交国际模板申请。" />{feedback}</main>;
  if (receipt) return <main className="intl-template-page"><section className="service-result">
    <Result status="success" title="国际模板申请已提交" subTitle={`${receipt.name} 已提交；受理不等于审核通过。`} />
    {feedback}
    <p>当前消息组：{receipt.subAccount}</p>
    {receipt.templateId && <p>模板ID：{receipt.templateId}</p>}
    {receipt.templateId && <Button htmlType="button" loading={lookup.busy} disabled={lookup.busy} onClick={refreshStatus}>刷新审核状态</Button>}
    {status && <p>{status.rows.length ? `本次匹配 ${status.matchedCount} 条，展示 ${status.rows.length} 条。${status.rows.map(row => formatOverseasTemplateStatus(row, receipt.applyId)).join('，')}`
      : '暂未查到该模板的审核记录，请稍后刷新。'}</p>}
  </section></main>;
  return <main className="intl-template-page" ref={form}>
    <header className="intl-template-header"><h1>创建国际/港澳台短信模板</h1><p>填写模版信息，点击确定提交申请。</p></header>
    {feedback}
    {operation.uncertain && attempt && <Alert type="warning" title="申请结果待核实" content={<>
      <p>请核对消息组 {attempt.subAccount} 中名称为「{attempt.name}」的申请；不要重复提交。</p>
      <Button htmlType="button" loading={lookup.busy} disabled={lookup.busy} onClick={refreshStatus}>查询同名记录</Button>
      {status && (status.rows.length ? <><p>本次查询匹配 {status.matchedCount} 条同名记录，展示 {status.rows.length} 条。</p>
        <ul>{status.rows.map((row, index) => <li key={index}>{[row.templateId, formatOverseasTemplateStatus(row)].filter(Boolean).join(' · ')}</li>)}</ul></>
        : <p>暂未查到同名记录，申请结果仍待核实。</p>)}
    </>} />}
    <section className="intl-template-panel" onKeyDown={event => {
      if (event.key === 'Enter' && !event.nativeEvent?.isComposing && event.target instanceof HTMLInputElement && event.target.getAttribute('role') !== 'combobox' && event.target.type !== 'checkbox') {
        event.preventDefault(); submit();
      }
    }}>
      <OverseasTemplateFields values={values} groups={groups} currentGroup={currentGroup}
        locked={operation.busy || operation.uncertain} errors={fieldErrors} update={update} />
      <footer className="intl-template-actions">
        <div>{groups.failed && <Button htmlType="button" type="text" disabled={operation.busy || operation.uncertain}
          onClick={() => operation.run(() => loadGroups(1))}>重新加载消息组</Button>}
          {!currentGroup && groups.rows.length < groups.total && <Button htmlType="button" type="text" disabled={operation.busy || operation.uncertain}
            onClick={() => operation.run(() => loadGroups(groups.page + 1))}>加载更多消息组</Button>}</div>
        <div><Button htmlType="button" disabled={operation.busy || operation.uncertain} onClick={cancel}>取消</Button>
          <Button htmlType="button" type="primary" loading={operation.busy} disabled={operation.busy || operation.uncertain} onClick={submit}>确定</Button></div>
      </footer>
    </section>
  </main>;
}
