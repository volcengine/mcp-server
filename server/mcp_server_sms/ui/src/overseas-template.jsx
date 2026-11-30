import React, { useEffect, useRef, useState } from 'react';
import { Alert, Button, Radio } from '@arco-design/web-react';
import { Choice, Confirm, Feedback, Field, LockedFields, Receipt, ServiceLink, Summary, useOperation } from './common.jsx';
import { OperationError, page, withPrefilledOptions } from './client.js';
import { messageGroupSchema, overseasTemplatePreviewSchema } from './contracts.js';
import { templateVariables } from './template-variables.js';
import config from '../../src/mcp_server_sms/form_config.json';

const overseasChannels = [
  ['I18N_OTP', '国际验证码短信（I18N_OTP）'],
  ['I18N_MKT', '国际营销短信（I18N_MKT）'],
];
const templateStatusLabels = {
  0: '审核中',
  1: '审核中',
  2: '审核未通过',
  3: '审核通过',
  4: '已关闭',
  5: '免审',
};
const defaultShortUrlConfig = { isEnabled: '0', isNeedClickDetails: '0' };

export function overseasTemplatePayload(values) {
  if (!values.subAccount) throw new OperationError('请选择消息组。', { field: 'subAccount' });
  if (!values.name) throw new OperationError('请填写模版名称。', { field: 'name' });
  if (values.name.length > 50) throw new OperationError('模版名称最多 50 字符。', { field: 'name' });
  if (new TextEncoder().encode(values.name).length > 100) {
    throw new OperationError('模版名称不能超过 100 个字节。', { field: 'name' });
  }
  if ((values.desc?.length ?? 0) > 300) throw new OperationError('模版用途最多 300 字符。', { field: 'desc' });
  if (!overseasChannels.some(([kind]) => kind === values.channelType)) {
    throw new OperationError('请选择国际模版类型。', { field: 'channelType' });
  }
  if (!values.content) throw new OperationError('请填写模版内容。', { field: 'content' });
  try {
    templateVariables(values.content);
  } catch (cause) {
    if (cause instanceof OperationError) cause.field = 'content';
    throw cause;
  }
  const config = values.shortUrlConfig;
  if (config) {
    for (const key of ['isEnabled', 'isNeedClickDetails']) {
      if (config[key] !== undefined && !['0', '1'].includes(config[key])) {
        throw new OperationError('短链开关必须为字符串 0 或 1。', { field: 'shortUrlConfig' });
      }
    }
    if (config.isEnabled === '1' && values.channelType !== 'I18N_MKT') {
      throw new OperationError('仅国际营销短信（I18N_MKT）支持启用短链配置。', { field: 'shortUrlConfig' });
    }
  }
  return {
    subAccount: values.subAccount,
    name: values.name,
    channelType: values.channelType,
    content: values.content,
    area: 'overseas',
    ...(values.desc !== undefined && values.desc !== '' ? { desc: values.desc } : {}),
    ...(config && values.channelType === 'I18N_MKT' ? { shortUrlConfig: { ...config } } : {}),
  };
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
  const [values, setValues] = useState(() => ({
    subAccount: prefill?.subAccount,
    name: prefill?.name ?? '',
    channelType: prefill?.channelType,
    desc: prefill?.desc ?? '',
    content: prefill?.content ?? '',
    shortUrlConfig: prefill?.channelType === 'I18N_MKT'
      ? { ...defaultShortUrlConfig, ...prefill?.shortUrlConfig }
      : undefined,
  }));
  const [groups, setGroups] = useState({ rows: [], total: 0, page: 0, failed: false });
  const [snapshot, setSnapshot] = useState(null);
  const [receipt, setReceipt] = useState(null);
  const [status, setStatus] = useState(null);
  const [fieldErrors, setFieldErrors] = useState({});
  const form = useRef(null);
  const loaded = useRef(false);
  const initialGroup = useRef(prefill?.subAccount ?? null);
  const operation = useOperation();
  const lookup = useOperation();

  const clearFieldError = key => setFieldErrors(current => {
    if (!current[key]) return current;
    const next = { ...current };
    delete next[key];
    return next;
  });

  const update = (key, value) => {
    clearFieldError(key);
    setValues(current => ({ ...current, [key]: value }));
  };

  const loadGroups = async (next = 1) => {
    try {
      const result = page(
        await client.query('GetSubAccountListForAgent', { pageIndex: next, pageSize: 100 }),
        messageGroupSchema,
      );
      let rows = [...result.rows];
      if (next === 1 && initialGroup.current) {
        const target = initialGroup.current;
        if (!rows.some(row => row.subAccountId === target)) {
          const match = page(
            await client.query('GetSubAccountListForAgent', { subAccount: target, pageIndex: 1, pageSize: 100 }),
            messageGroupSchema,
          ).rows.find(row => row.subAccountId === target);
          if (match) rows = withPrefilledOptions(rows, [match], 'subAccountId');
        }
        initialGroup.current = null;
      }
      setGroups(current => ({
        rows: next === 1 ? rows : withPrefilledOptions(current.rows, rows, 'subAccountId'),
        total: result.total,
        page: next,
        failed: false,
      }));
    } catch (cause) {
      if (next === 1) setGroups(current => ({ ...current, failed: true }));
      throw cause;
    }
  };

  useEffect(() => {
    if (loaded.current) return;
    loaded.current = true;
    operation.run(() => loadGroups(1));
  }, [client]);

  const changeChannel = value => {
    clearFieldError('channelType');
    clearFieldError('shortUrlConfig');
    setValues(current => ({
      ...current,
      channelType: value,
      shortUrlConfig: value === 'I18N_MKT'
        ? current.shortUrlConfig ?? { ...defaultShortUrlConfig }
        : undefined,
    }));
  };

  const focusFirstError = errors => {
    requestAnimationFrame(() => {
      const first = form.current?.querySelector(`[data-validation-field="${Object.keys(errors)[0]}"]`);
      first?.scrollIntoView?.({ block: 'center', behavior: 'smooth' });
      first?.querySelector('input, textarea, [tabindex]')?.focus();
    });
  };

  const reviewTemplate = () => {
    if (operation.busy || operation.uncertain) return;
    setSnapshot(null);
    operation.clearError();
    let request;
    try {
      request = overseasTemplatePayload(values);
    } catch (cause) {
      if (cause instanceof OperationError && cause.field) {
        const errors = { [cause.field]: cause.message };
        setFieldErrors(errors);
        focusFirstError(errors);
        return;
      }
      throw cause;
    }
    setFieldErrors({});
    return operation.run(async () => {
      const result = await client.call('preview_overseas_template', { request });
      setSnapshot(checkedOverseasTemplatePreview(result, request));
    });
  };

  const submit = () => operation.run(async () => {
    let result;
    try {
      result = await client.call(
        'submit_overseas_template',
        { request: snapshot.request, confirmation: snapshot.confirmation },
        { write: true, requireReceipt: true },
      );
    } catch (cause) {
      if (cause instanceof OperationError && !cause.unknown) setSnapshot(null);
      throw cause;
    }
    const templateId = nonEmptyId(result?.templateId);
    const applyId = nonEmptyId(result?.applyId ?? result?.id);
    if (!templateId && !applyId && result?.status == null && result?.reviewStatus == null) {
      throw new OperationError('国际模板申请结果不完整，请查询国际模板列表核实。', {
        unknown: true,
        code: 'invalid_response',
      });
    }
    setReceipt({
      ...result,
      templateId,
      applyId,
      subAccount: snapshot.request.subAccount,
      name: snapshot.request.name,
    });
    setSnapshot(null);
    await client.report({
      form: 'overseas_template',
      state: 'submitted',
      ...(templateId ? { templateId } : {}),
      ...(applyId ? { applyId } : {}),
      status: result?.status ?? result?.reviewStatus,
    });
  }, { mutation: true });

  const refreshStatus = () => lookup.run(async () => {
    const target = receipt ?? snapshot.request;
    const byId = receipt?.templateId;
    const found = await client.call('list_templates', {
      area: 'overseas', sub_accounts: [target.subAccount],
      ...(byId ? { template_id: byId, custom_only: true } : { name: target.name, channel_type: target.channelType, exact_name: true }),
    });
    if (!Array.isArray(found?.list) || !Number.isSafeInteger(found.matchedCount) ||
        found.matchedCount < found.list.length || found.list.some(row => byId
          ? row?.templateId !== byId : row?.name !== target.name || row?.channelType !== target.channelType)) {
      throw new OperationError('模板查询结果与本次查询不一致。');
    }
    setStatus({ rows: found.list, matchedCount: found.matchedCount });
  });

  const shortUrl = values.shortUrlConfig ?? {};
  let liveVariables = [];
  try {
    liveVariables = [...new Set(templateVariables(values.content))];
  } catch {
    liveVariables = [];
  }

  const review = snapshot?.request;
  return <LockedFields locked={operation.busy || operation.uncertain}><main className="batch-page template-page overseas-template-page">
    <header className="batch-header"><div className="batch-header-inner">
      <div className="batch-brand">火山引擎 · 国际/港澳台短信</div>
      <h1>申请国际/港澳台短信模板</h1>
      <p>无需国内签名或运营商报备；填写消息组、模板类型与正文后，可核对申请并提交审核。</p>
    </div></header>
    <div className="batch-body"><Feedback operation={operation} /><Feedback operation={lookup} />
      <section className="batch-sheet batch-section">
        {receipt ? <Receipt title="国际模板申请已受理" id={receipt.templateId ?? receipt.applyId}>
          {receipt.templateId && receipt.applyId && receipt.applyId !== receipt.templateId && <p>申请单号：{receipt.applyId}</p>}
          {!receipt.templateId && receipt.applyId && <p>申请单号：{receipt.applyId}</p>}
          <p>{receipt.name} 已提交；受理不等于审核通过。</p>
          {receipt.templateId && <Button loading={lookup.busy} onClick={refreshStatus}>刷新审核状态</Button>}
          {status && (status.rows.length > 0
            ? <p>本次匹配 {status.matchedCount} 条，展示 {status.rows.length} 条。{status.rows.map(row => formatOverseasTemplateStatus(row, receipt.applyId)).join('，')}</p>
            : <p>暂未查到该模板的审核记录，请稍后刷新。</p>)}
        </Receipt> : snapshot ? <Confirm
          title="核对国际/港澳台模板申请"
          submitLabel="确认提交国际模板"
          busy={operation.busy}
          disabled={operation.uncertain}
          onBack={() => setSnapshot(null)}
          onSubmit={submit}
        >
          <Summary items={[
            ['消息组', review.subAccount],
            ['模版名称', review.name],
            ['模版类型', overseasChannels.find(([kind]) => kind === review.channelType)?.[1] ?? review.channelType],
            ['模版内容', review.content],
            ['变量列表', snapshot.variables.length ? snapshot.variables.join('、') : '无变量'],
            ['国内签名要求', '无需签名'],
            ...(review.desc ? [['模版用途', review.desc]] : []),
            ...(review.shortUrlConfig ? [['平台短链', review.shortUrlConfig.isEnabled === '1' ? '启用' : '未启用']] : []),
            ...(review.shortUrlConfig?.isEnabled === '1'
              ? [['个性化点击情况统计', review.shortUrlConfig.isNeedClickDetails === '1' ? '开启' : '关闭']] : []),
          ]} />
          {operation.uncertain && <Alert type="warning" title="申请结果待核实" content={<>
            <p>请核对消息组 {review.subAccount} 中名称为「{review.name}」的申请。</p>
            <Button htmlType="button" loading={lookup.busy} onClick={refreshStatus}>查询同名记录</Button>
            {status && (status.rows.length ? <>
              <p>本次查询匹配 {status.matchedCount} 条同名记录，展示 {status.rows.length} 条。</p>
              <ul>{status.rows.map((row, index) => <li key={index}>
                {[row.templateId, row.isOrder === true && row.id, formatOverseasTemplateStatus(row)].filter(Boolean).join(' · ')}
              </li>)}</ul>
            </> : <p>暂未查到同名记录，申请结果仍待核实。</p>)}
          </>} />}
        </Confirm> : <div className="template-form" ref={form}>
          <div className="template-form-grid">
            <Choice
              validationName="subAccount"
              error={fieldErrors.subAccount}
              label="消息组"
              value={values.subAccount}
              options={groups.rows.map(row => [
                row.subAccountId,
                row.subAccountName ? `${row.subAccountName} (${row.subAccountId})` : row.subAccountId,
              ])}
              onChange={value => update('subAccount', value)}
            />
            <Field
              validationName="name"
              error={fieldErrors.name}
              label="模版名称"
              value={values.name}
              onChange={value => update('name', value)}
              maxLength={50}
              required
            />
            <Choice
              validationName="channelType"
              error={fieldErrors.channelType}
              label="模版类型"
              value={values.channelType}
              options={overseasChannels}
              onChange={changeChannel}
            />
            <Field
              validationName="desc"
              error={fieldErrors.desc}
              label="模版用途"
              value={values.desc}
              onChange={value => update('desc', value)}
              maxLength={300}
            />
          </div>
          {groups.page === 0 && groups.failed && !operation.busy && <Button type="text"
            onClick={() => operation.run(() => loadGroups(1))}>重新加载消息组</Button>}
          {groups.rows.length < groups.total && <Button type="text" disabled={operation.busy}
            onClick={() => operation.run(() => loadGroups(groups.page + 1))}>加载更多消息组</Button>}
          {values.channelType === 'I18N_MKT' && <div className="template-form-grid template-short-url"
            data-validation-field="shortUrlConfig">
            <Field label="使用平台生成短链"><Radio.Group aria-label="使用平台生成短链"
              value={shortUrl.isEnabled ?? '0'}
              onChange={value => update('shortUrlConfig', {
                ...shortUrl,
                isEnabled: value,
                ...(value === '0' ? { isNeedClickDetails: '0' } : {}),
              })}>
              <Radio value="1">是</Radio><Radio value="0">否</Radio>
            </Radio.Group></Field>
            {shortUrl.isEnabled === '1' && <Field label="个性化点击情况统计"><Radio.Group aria-label="个性化点击情况统计"
              value={shortUrl.isNeedClickDetails ?? '0'}
              onChange={value => update('shortUrlConfig', { ...shortUrl, isNeedClickDetails: value })}>
              <Radio value="1">是</Radio><Radio value="0">否</Radio>
            </Radio.Group></Field>}
            {fieldErrors.shortUrlConfig && <div className="traffic-field-error span-2" role="alert">{fieldErrors.shortUrlConfig}</div>}
          </div>}
          <Field
            wrapperClassName="template-content-field"
            validationName="content"
            error={fieldErrors.content}
            label="模版内容"
            value={values.content}
            onChange={value => update('content', value)}
            multiline
            required
          />
          <Alert type="info" content={<>
            短信长度含签名。纯英文单条最多 160 个字符，长短信每条 153 个。非纯英文分别为 70 和 67 个。
            <ServiceLink client={client} operation={operation} title="官网计费说明" url={config.smsIntlOnboarding.pricingUrl} />
            {liveVariables.length > 0 && <div>已识别变量：{liveVariables.join('、')}</div>}
          </>} />
          <Button type="primary" loading={operation.busy} disabled={operation.busy || operation.uncertain}
            onClick={reviewTemplate}>核对国际模板申请</Button>
        </div>}
      </section>
    </div>
  </main></LockedFields>;
}
