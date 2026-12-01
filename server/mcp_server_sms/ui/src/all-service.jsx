import React, { useEffect, useRef, useState } from 'react';
import { Alert, Button, Checkbox, Result, Spin } from '@arco-design/web-react';
import { IconMessage } from '@arco-design/web-react/icon';
import config from '../../src/mcp_server_sms/form_config.json';
import { Feedback, ServiceLink, useOperation } from './common.jsx';
import { pendingStates, productProfiles, statusLabels, submittableStates, uncertainServiceWrite } from './service.jsx';

const supportedProducts = ['sms', 'sms_intl'];
const consentLabel = '我已阅读并同意以上协议，并确认办理所选短信商品。';

export function AllServiceForm({ client }) {
  const [view, setView] = useState(null);
  const [selected, setSelected] = useState([]);
  const [agreed, setAgreed] = useState(false);
  const [cancelled, setCancelled] = useState(false);
  const [receipt, setReceipt] = useState(null);
  const pending = useRef(new Map());
  const available = useRef(new Set());
  const live = useRef(true);
  const ended = useRef(false);
  const operation = useOperation();
  const writeOperation = useOperation();
  const busy = operation.busy || writeOperation.busy;
  const report = payload => client.report({ form: 'service', product: 'all', ...payload });
  const protect = latest => ({ ...latest, items: latest.items.map(row => {
    if (!supportedProducts.includes(row.product)) return null;
    if (pendingStates.has(row.status)) pending.current.set(row.product, row.status);
    else if (row.status === 'available') {
      pending.current.delete(row.product); available.current.add(row.product);
    } else if (['product_forced_closed', 'account_disabled', 'arrears_closed', 'expired_closed'].includes(row.status)) {
      pending.current.delete(row.product); available.current.delete(row.product);
    } else if (pending.current.has(row.product)) return { ...row, status: pending.current.get(row.product) };
    if (available.current.has(row.product) && row.status === 'activation_required') return { ...row, status: 'available' };
    return row;
  }).filter(Boolean) });
  const refresh = () => operation.run(async () => {
    const latest = await client.call('get_sms_service_onboarding', { product: 'all' });
    if (!live.current || ended.current) return;
    setView(protect(latest)); setSelected([]); setAgreed(false);
    if (supportedProducts.every(p => latest.items.some(row => row.product === p && row.status === 'available'))) {
      await report({ state: 'available', products: supportedProducts });
    }
  });
  useEffect(() => {
    live.current = true; refresh();
    return () => { live.current = false; };
  }, [client]);
  const changeSelection = (product, checked) => {
    setSelected(previous => supportedProducts.filter(p => p === product ? checked : previous.includes(p)));
    setAgreed(false); setReceipt(null);
  };
  const selection = view?.selectionOptions?.find(option => option.products.length === selected.length
    && selected.every(p => option.products.includes(p)));
  const commonProtocols = config.smsOnboarding.protocols.filter(protocol =>
    config.smsIntlOnboarding.protocols.some(item => item.id === protocol.id));
  const protocols = selection?.protocols ?? (selected.length ? [] : commonProtocols);
  const canConfirm = Boolean(selection?.confirmation && selected.length
    && selected.every(p => !pending.current.has(p)
      && submittableStates.has(view.items.find(row => row.product === p)?.status)) && !writeOperation.uncertain);
  const submit = () => writeOperation.run(async () => {
    if (!agreed || !canConfirm || ended.current) return;
    const products = [...selected];
    setAgreed(false);
    try {
      const result = await client.call('submit_sms_service_onboarding', {
        product: 'all', products, confirmation: selection.confirmation,
      }, { write: true, requireReceipt: true });
      if (!live.current) return;
      setReceipt(result); setView(protect(result)); setSelected([]);
      await report({ state: result.status, products,
        results: result.items.filter(row => products.includes(row.product)).map(row => ({ product: row.product, state: row.status })),
        requestId: result.requestId });
    } catch (cause) {
      if (live.current) {
        if (uncertainServiceWrite(cause)) {
          products.forEach(p => pending.current.set(p, 'submission_outcome_unknown'));
        }
        setSelected([]);
        setView(previous => protect({ ...previous, confirmation: undefined, protocols: [], selectionOptions: [] }));
      }
      throw cause;
    }
  }, { mutation: true });
  const abandon = () => operation.run(async () => {
    if (ended.current || pending.current.size || writeOperation.uncertain) return;
    ended.current = true; setCancelled(true);
    await report({ state: 'abandoned' });
  });
  if (cancelled) return <main className="service-page"><Result status="info" title="已取消开通"
    subTitle="本次页面已结束，不会再提交开通请求。" /></main>;
  const completedProducts = receipt?.products ?? supportedProducts;
  const completedRows = completedProducts.map(p => view?.items.find(row => row.product === p));
  const completed = completedProducts.length > 0 && completedRows.every(row => row?.status === 'available')
    && receipt?.status !== 'protocol_confirmation_failed';
  if (completed) return <main className="service-page"><section className="service-result">
    <Result status="success" title={receipt ? '短信服务开通成功' : '短信服务已开通'}
      subTitle={`${completedProducts.map(p => productProfiles[p].name).join('、')}已开通，相关协议已生效。`} />
    <Feedback operation={operation} /><Feedback operation={writeOperation} />
    {completedRows.map(row => <React.Fragment key={row.product}>
      {row.failure && <Feedback operation={{ error: { ...row.failure.error, requestId: row.failure.request_id } }} />}
      {row.refreshFailure && <Feedback operation={{ error: { ...row.refreshFailure.error, requestId: row.refreshFailure.request_id } }} />}
    </React.Fragment>)}
    <footer className="service-support">
      {view.businessName && <p>账号主体：{view.businessName}</p>}
      {receipt?.requestId && <p>本次请求编号：{receipt.requestId}</p>}
      <div className="service-support-actions">
        <ServiceLink client={client} operation={operation} title="打开短信控制台" url={view.consoleUrl} />
      </div>
    </footer>
  </section></main>;
  return <main className="service-page">
    <header className="service-header">
      <div className="service-brand">火山引擎短信</div><h1>短信商品服务开通</h1>
      <p>本期支持国内短信和国际/港澳台短信。请选择需要办理的商品，不会默认全部开通。</p>
    </header>
    <Feedback operation={operation} /><Feedback operation={writeOperation} />
    {!view ? <div className="service-loading">{!operation.error && <Spin dot tip="正在查询短信商品状态。" />}</div> : <>
      <section className="service-panel">
        {view.items.map(current => {
          const row = { ...receipt?.items.find(item => item.product === current.product), ...current };
          return <div className="service-product service-product-choice" key={row.product}>
          <Checkbox checked={selected.includes(row.product)} aria-label={`选择${productProfiles[row.product].name}`}
            disabled={busy || writeOperation.uncertain || !submittableStates.has(row.status)}
            onChange={checked => changeSelection(row.product, checked)} />
          <div className="service-product-icon" aria-hidden="true"><IconMessage /></div>
          <div><h2>{productProfiles[row.product].name}</h2><p>{productProfiles[row.product].description}</p>
            {row.orderDetail && <p>订单说明：{row.orderDetail}</p>}
            {row.requestId && <p>请求编号：{row.requestId}</p>}
            {row.failure && <Feedback operation={{ error: { ...row.failure.error, requestId: row.failure.request_id } }} />}
            {row.refreshFailure && <Feedback operation={{ error: { ...row.refreshFailure.error, requestId: row.refreshFailure.request_id } }} />}
          </div>
        </div>; })}
        <div className="service-content">
          {receipt && <Alert type={receipt.status === 'available' ? 'success' : 'warning'}
            content={receipt.status === 'available' ? '所选商品服务与相关协议已生效。'
              : receipt.status === 'protocol_confirmation_failed' ? `部分协议签署失败，未发起商品开通。协议编号：${receipt.failedDocuments.join('、')}。请刷新状态后重新阅读并同意协议。`
                : '所选商品办理尚未全部完成，请按每个商品的状态核对。刷新不会重复提交。'} />}
          {receipt && <ul className="service-outcomes">{view.items.filter(row => receipt.products.includes(row.product)).map(row =>
            <li key={row.product}>{productProfiles[row.product].name}：{row.status === 'available' ? '已开通' : statusLabels[row.status] ?? '状态待核对'}</li>)}</ul>}
          {!receipt && view.items.some(row => !submittableStates.has(row.status)) && <Alert type="info"
            content={view.items.filter(row => !submittableStates.has(row.status)).map(row =>
              `${productProfiles[row.product].name}：${row.status === 'available' ? '已开通，无需重复办理' : statusLabels[row.status] ?? '状态待核对'}`).join('；')} />}
          {selected.length > 0 && <p>本次选择：{selected.map(p => productProfiles[p].name).join('、')}</p>}
          <h2>服务协议</h2>
          <p className="service-hint">{selected.length ? '以下为所选商品的服务协议，公共协议仅展示一次。' : '请选择商品，所选商品的专属协议将直接展示。'}</p>
          <ol className="service-protocols">{protocols.map((protocol, index) => <li key={protocol.id}>
            <span className="service-protocols-index">{index + 1}</span>
            <ServiceLink client={client} operation={operation} title={protocol.title} url={protocol.url} />
          </li>)}</ol>
          <div className="service-consent"><Checkbox checked={agreed} disabled={busy || !canConfirm} onChange={setAgreed}>{consentLabel}</Checkbox></div>
          {view.status === 'selection_unavailable' && <Alert type="warning" content="所选商品状态已变化，请刷新后重新选择。" />}
          <p className="service-hint">已开通商品无需重复开通。欠费、关停或状态待核对的商品请到控制台处理。</p>
          <div className="service-actions"><Button type="primary" htmlType="button" loading={writeOperation.busy}
            disabled={!agreed || !canConfirm || busy} onClick={submit}>同意协议并开通</Button></div>
        </div>
      </section>
      <footer className="service-support">
        {view.businessName && <p>账号主体：{view.businessName}</p>}
        {receipt?.requestId && <p>本次请求编号：{receipt.requestId}</p>}
        <div className="service-support-actions">
          <ServiceLink client={client} operation={operation} title="打开短信控制台" url={view.consoleUrl} />
        </div>
      </footer>
    </>}
    <div className="service-actions">
      <Button htmlType="button" disabled={busy || pending.current.size > 0 || writeOperation.uncertain} onClick={abandon}>取消</Button>
      <Button htmlType="button" disabled={busy} onClick={refresh}>刷新服务状态</Button>
    </div>
  </main>;
}
