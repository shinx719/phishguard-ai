// Safe demo messages: fictional organisations, reserved domains (RFC 2606: .example,
// example.com) and anonymised data. None of the links lead anywhere.
export interface DemoMessage {
  id: string
  title: string
  kind: string
  text: string
}

export const DEMO_MESSAGES: DemoMessage[] = [
  {
    id: 'personal',
    title: 'Личное сообщение',
    kind: 'обычная переписка',
    text:
      'Hi Sam, thanks for the notes from Tuesday. I moved our study session to Friday at 5 pm ' +
      'in the library, second floor. Bring the draft of chapter two and we can go through ' +
      'the comments together. See you there!',
  },
  {
    id: 'notification',
    title: 'Легитимное уведомление',
    kind: 'служебное письмо',
    text:
      'Hello team,\n\nThe quarterly budget review is scheduled for Thursday at 10:00 in ' +
      'conference room B. Please review the attached spreadsheet before the meeting and send ' +
      'me any questions about your department lines by Wednesday afternoon.\n\nThanks,\nMaria',
  },
  {
    id: 'phishing',
    title: 'Подозрительное сообщение',
    kind: 'имитация банка',
    text:
      'Dear Customer,\n\nWe detected unusual sign-in activity on your Northwind Bank account. ' +
      'Your account has been temporarily suspended. To restore access you must verify your ' +
      'identity within 24 hours.\n\nClick here to confirm your account details: ' +
      'http://northwind-bank.secure-verify.example/login\n\nPlease enter your password and ' +
      'card number to complete verification. Failure to do so will result in permanent ' +
      'closure of your account.\n\nNorthwind Bank Security Team',
  },
  {
    id: 'ambiguous',
    title: 'Неоднозначное сообщение',
    kind: 'похоже на рассылку',
    text:
      'Your monthly statement is now available. Log in to your online account to view it. ' +
      'If you did not request paperless statements, contact customer service at ' +
      'support@example.com.',
  },
  {
    id: 'russian',
    title: 'SMS на русском',
    kind: 'имитация банка, русский язык',
    text:
      'Уважаемый клиент! Ваша карта заблокирована из-за подозрительной операции. Срочно ' +
      'перейдите по ссылке http://card-unlock.example и введите код из СМС.',
  },
  {
    id: 'russian-legit',
    title: 'Уведомление на русском',
    kind: 'легитимное; известная ошибка модели',
    text:
      'Здравствуйте! Ваш заказ №4821 доставлен в пункт выдачи на ул. Примерной, 12. ' +
      'Заберите его до 18 декабря, при получении назовите номер заказа.',
  },
]
