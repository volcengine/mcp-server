import React from 'react';
import { cleanup, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, expect, it, vi } from 'vitest';
import { Feedback, ServiceLink, useOperation } from './common.jsx';
import { openPreviewLink } from '../dev/preview-links.js';

const url = 'https://www.volcengine.com/docs/6256/68938';
afterEach(() => { cleanup(); vi.restoreAllMocks(); });

it('宿主支持链接时保留真实 href，点击只走宿主，不导航当前表单', async () => {
  const openLink = vi.fn().mockResolvedValue();
  const run = vi.fn(fn => fn());
  render(<ServiceLink client={{ canOpenLinks: () => true, openLink }} operation={{ run, busy: false }} title="产品和服务协议" url={url} />);
  const link = screen.getByRole('link', { name: '产品和服务协议' });
  expect(link.href).toBe(url);
  await userEvent.setup().click(link);
  expect(openLink).toHaveBeenCalledWith(url);
  expect(run).toHaveBeenCalledTimes(1);
});

it('宿主不支持链接时提供原生新窗口链接及可复制地址', () => {
  render(<ServiceLink client={{ canOpenLinks: () => false }} operation={{ busy: false }} title="协议" url={url} />);
  const link = screen.getByRole('link', { name: '协议' });
  expect(link.href).toBe(url);
  expect(link.target).toBe('_blank');
  expect(link.rel).toBe('noopener noreferrer');
  expect(screen.getByText(url)).toBeTruthy();
  expect(screen.getByText(/若客户端拦截打开/)).toBeTruthy();
});

it('宿主拒绝打开时显示错误，不绕过宿主安全策略', async () => {
  const openLink = vi.fn().mockRejectedValue(new Error('blocked'));
  function Page() {
    const operation = useOperation();
    return <><ServiceLink client={{ canOpenLinks: () => true, openLink }} operation={operation} title="协议" url={url} /><Feedback operation={operation} /></>;
  }
  render(<Page />);
  await userEvent.setup().click(screen.getByRole('link', { name: '协议' }));
  await screen.findByRole('alert');
  expect(openLink).toHaveBeenCalledTimes(1);
});

it.each(['javascript:alert(1)', 'data:text/html,test', 'https://user:password@example.com', '/relative'])('不为危险或不完整地址 %s 生成链接', value => {
  render(<ServiceLink client={{ canOpenLinks: () => true }} operation={{ busy: false }} title="协议" url={value} />);
  expect(screen.queryByRole('link')).toBeNull();
});

it('本地宿主在顶层打开官方 HTTPS 链接，不放宽 iframe 权限', () => {
  const open = vi.fn();
  expect(openPreviewLink(url, open)).toEqual({});
  expect(open).toHaveBeenCalledWith(url, '_blank', 'noopener,noreferrer');
});

it.each(['https://example.com', 'http://www.volcengine.com', 'javascript:alert(1)', 'https://www.volcengine.com.evil.test', 'https://user:password@www.volcengine.com'])('本地宿主拒绝非受信地址 %s', value => {
  const open = vi.fn();
  expect(openPreviewLink(value, open)).toEqual({ isError: true });
  expect(open).not.toHaveBeenCalled();
});
