import React, { useEffect, useState } from 'react'
import { Card, DatePicker, Select, Button, Table, Space, message, Spin } from 'antd'
import { apiUrl } from '../api'
import { DownloadOutlined } from '@ant-design/icons'

const { RangePicker } = DatePicker

export default function Reports() {
  const [stores, setStores] = useState([])
  const [storeId, setStoreId] = useState(null)
  const [dateRange, setDateRange] = useState([])
  const [loadingStores, setLoadingStores] = useState(false)
  const [exporting, setExporting] = useState(false)

  useEffect(() => {
    setLoadingStores(true)
    fetch(apiUrl('/api/stores'))
      .then((r) => r.json())
      .then((j) => {
        const storeData = j.data || []
        setStores(storeData)
        if (storeData.length && storeId === null) {
          setStoreId(storeData[0].id)
        }
      })
      .catch(() => setStores([]))
      .finally(() => setLoadingStores(false))
  }, [])

  const handleExport = async () => {
    setExporting(true)
    try {
      const params = new URLSearchParams()
      if (storeId !== null) params.append('toko_id', storeId)
      if (dateRange.length === 2) {
        params.append('start_date', dateRange[0].format('YYYY-MM-DD'))
        params.append('end_date', dateRange[1].format('YYYY-MM-DD'))
      }
      const response = await fetch(apiUrl(`/api/laporan/export?${params.toString()}`))
      if (!response.ok) {
        const err = await response.json()
        throw new Error(err.detail || 'Gagal mengekspor laporan')
      }
      const blob = await response.blob()
      const url = window.URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = 'laporan.csv'
      document.body.appendChild(link)
      link.click()
      link.remove()
      window.URL.revokeObjectURL(url)
      message.success('Laporan diekspor ke file CSV')
    } catch (error) {
      message.error(error.message)
    } finally {
      setExporting(false)
    }
  }

  return (
    <Card title="Laporan">
      <Space direction="vertical" size="large" style={{ width: '100%' }}>
        <Space wrap>
          {loadingStores ? (
            <Spin />
          ) : (
            <Select
              value={storeId}
              onChange={setStoreId}
              style={{ width: 260 }}
              options={stores.map((store) => ({ value: store.id, label: store.nama_toko }))}
            />
          )}
          <RangePicker onChange={(dates) => setDateRange(dates || [])} />
          <Button type="primary" icon={<DownloadOutlined />} onClick={handleExport} loading={exporting}>
            Ekspor CSV
          </Button>
        </Space>
        <p>Gunakan filter Toko dan range tanggal untuk mengunduh laporan pesanan sebagai CSV.</p>
      </Space>
    </Card>
  )
}
