import React, { useState } from 'react'
import { Button, Modal } from 'antd'

export default function PdfPreviewButton({ pesananId, disabled }) {
  const [visible, setVisible] = useState(false)

  return (
    <>
      <Button type="link" disabled={disabled} onClick={() => setVisible(true)}>
        Preview PDF
      </Button>
      <Modal
        open={visible}
        title="Preview PDF Sumber"
        footer={null}
        width={920}
        onCancel={() => setVisible(false)}
      >
        <iframe
          title="PDF sumber"
          src={`/api/pesanan/${pesananId}/source`}
          style={{ width: '100%', height: '80vh', border: 0 }}
        />
      </Modal>
    </>
  )
}
