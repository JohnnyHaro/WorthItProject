const headphonesDemo = {
  profile: {
    income: '2000.00',
    expenses: '1650.00',
    minimum_debt_payment: '100.00',
    checking: '400.00',
    savings: '450.00',
    total_debt: '1200.00',
  },
  goalEnabled: true,
  goal: { name: 'Emergency fund', target: '1000.00', contribution: '100.00' },
  purchase: { name: 'Headphones', price: '80.00' },
};

const backpackDemo = {
  profile: {
    income: '2500.00',
    expenses: '2030.00',
    minimum_debt_payment: '120.00',
    checking: '510.00',
    savings: '600.00',
    total_debt: '1800.00',
  },
  goalEnabled: true,
  goal: { name: 'Next semester’s books', target: '1400.00', contribution: '240.00' },
  purchase: { name: 'Backpack', price: '180.00' },
};

const monitorDemo = {
  profile: {
    income: '1700.00',
    expenses: '1360.00',
    minimum_debt_payment: '90.00',
    checking: '95.00',
    savings: '275.00',
    total_debt: '',
  },
  goalEnabled: false,
  goal: { name: '', target: '', contribution: '' },
  purchase: { name: 'Monitor', price: '160.00' },
};

// These fixed examples cover all three verdicts, including an optional goal.
export const demoProfiles = [headphonesDemo, backpackDemo, monitorDemo];
