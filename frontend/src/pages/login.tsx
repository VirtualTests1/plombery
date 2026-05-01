import { useMutation, useQuery } from '@tanstack/react-query'
import { Card, Title, Text, Button, Tab, TabList, TabGroup, TabPanels, TabPanel } from '@tremor/react'
import React, { SVGProps, useState } from 'react'
import { useNavigate, useLocation } from 'react-router'

import { getApiUrl, getAuthProviders, login, register, setAuthToken } from '@/repository'
import MicrosoftIcon from '@/components/icons/microsoft'
import GoogleIcon from '@/components/icons/google'
import { twMerge } from 'tailwind-merge'
import { UserLogin, UserRegister } from '@/types'

const ICONS: Record<string, React.FC<SVGProps<SVGSVGElement>>> = {
  google: GoogleIcon,
  microsoft: MicrosoftIcon,
}

const LoginForm: React.FC = () => {
  const navigate = useNavigate()
  const location = useLocation()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')

  const loginMutation = useMutation({
    mutationFn: login,
    onSuccess: (data) => {
      setAuthToken(data.access_token)
      const from = (location.state as any)?.from?.pathname || '/'
      navigate(from, { replace: true })
    },
    onError: () => {
      setError('Invalid email or password')
    }
  })

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    if (!email || !password) {
      setError('Please fill in all fields')
      return
    }
    loginMutation.mutate({ email, password })
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      {error && (
        <div className="bg-red-50 dark:bg-red-900/20 text-red-600 dark:text-red-400 px-4 py-2 rounded-lg text-sm">
          {error}
        </div>
      )}
      
      <div>
        <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
          Email
        </label>
        <input
          type="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 bg-white dark:bg-gray-800 text-gray-900 dark:text-white"
          placeholder="Enter your email"
        />
      </div>
      
      <div>
        <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
          Password
        </label>
        <input
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 bg-white dark:bg-gray-800 text-gray-900 dark:text-white"
          placeholder="Enter your password"
        />
      </div>
      
      <Button
        type="submit"
        className="w-full"
        disabled={loginMutation.isPending}
      >
        {loginMutation.isPending ? 'Signing in...' : 'Sign In'}
      </Button>
    </form>
  )
}

const RegisterForm: React.FC = () => {
  const navigate = useNavigate()
  const location = useLocation()
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [error, setError] = useState('')

  const registerMutation = useMutation({
    mutationFn: register,
    onSuccess: (data) => {
      setAuthToken(data.access_token)
      const from = (location.state as any)?.from?.pathname || '/'
      navigate(from, { replace: true })
    },
    onError: (err: any) => {
      setError(err.message || 'Registration failed')
    }
  })

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    
    if (!email || !password) {
      setError('Please fill in all required fields')
      return
    }
    
    if (password !== confirmPassword) {
      setError('Passwords do not match')
      return
    }
    
    if (password.length < 6) {
      setError('Password must be at least 6 characters')
      return
    }
    
    registerMutation.mutate({
      email,
      password,
      name: name || undefined
    })
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      {error && (
        <div className="bg-red-50 dark:bg-red-900/20 text-red-600 dark:text-red-400 px-4 py-2 rounded-lg text-sm">
          {error}
        </div>
      )}
      
      <div>
        <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
          Name
          <span className="text-gray-400 ml-1">(Optional)</span>
        </label>
        <input
          type="text"
          value={name}
          onChange={(e) => setName(e.target.value)}
          className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 bg-white dark:bg-gray-800 text-gray-900 dark:text-white"
          placeholder="Enter your name"
        />
      </div>
      
      <div>
        <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
          Email
          <span className="text-red-500">*</span>
        </label>
        <input
          type="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 bg-white dark:bg-gray-800 text-gray-900 dark:text-white"
          placeholder="Enter your email"
          required
        />
      </div>
      
      <div>
        <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
          Password
          <span className="text-red-500">*</span>
        </label>
        <input
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 bg-white dark:bg-gray-800 text-gray-900 dark:text-white"
          placeholder="Enter your password (min 6 characters)"
          required
        />
      </div>
      
      <div>
        <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
          Confirm Password
          <span className="text-red-500">*</span>
        </label>
        <input
          type="password"
          value={confirmPassword}
          onChange={(e) => setConfirmPassword(e.target.value)}
          className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 bg-white dark:bg-gray-800 text-gray-900 dark:text-white"
          placeholder="Confirm your password"
          required
        />
      </div>
      
      <Button
        type="submit"
        className="w-full"
        disabled={registerMutation.isPending}
      >
        {registerMutation.isPending ? 'Creating account...' : 'Create Account'}
      </Button>
    </form>
  )
}

const OAuthProviders: React.FC = () => {
  const providersQuery = useQuery(getAuthProviders())

  if (!providersQuery.data || providersQuery.data.length === 0) {
    return null
  }

  return (
    <div className="space-y-3">
      <div className="relative">
        <div className="absolute inset-0 flex items-center">
          <div className="w-full border-t border-gray-300 dark:border-gray-600" />
        </div>
        <div className="relative flex justify-center text-sm">
          <span className="px-2 bg-white dark:bg-gray-800 text-gray-500">
            Or continue with
          </span>
        </div>
      </div>

      {providersQuery.data.map((provider) => {
        const Icon = ICONS[provider.id]

        return (
          <a
            key={provider.name}
            href={`${getApiUrl()}/auth/login`}
            className="w-full flex gap-4 tremor-Button-root shrink-0 justify-center items-center group font-medium rounded-tremor-default border dark:shadow-dark-tremor-input px-4 py-1.5 bg-white dark:bg-gray-700 border-gray-300 dark:border-gray-600 text-gray-700 dark:text-gray-200 hover:bg-gray-50 dark:hover:bg-gray-600 shadow-none no-underline"
          >
            {Icon && <Icon className="fill-current size-6" />}
            Sign in with {provider.name}
          </a>
        )
      })}
    </div>
  )
}

const LoginPage: React.FC = () => {
  return (
    <div
      className="bg-slate-100 dark:bg-slate-950 min-h-screen flex justify-center items-center"
      style={{
        backgroundImage: 'linear',
      }}
    >
      <div
        className={twMerge(
          'absolute inset-0',
          '[background-size:40px_40px]',
          'bg-center',
          '[background-image:linear-gradient(to_right,#e4e4e7_1px,transparent_1px),linear-gradient(to_bottom,#e4e4e7_1px,transparent_1px)]',
          'dark:[background-image:linear-gradient(to_right,#262626_1px,transparent_1px),linear-gradient(to_bottom,#262626_1px,transparent_1px)]'
        )}
      />
      <div className="pointer-events-none absolute inset-0 flex items-center justify-center bg-white [mask-image:radial-gradient(ellipse_at_center,transparent_20%,black)] dark:bg-black"></div>

      <Card className="w-full max-w-md mx-4">
        <div className="size-16 mx-auto mb-4 bg-tremor-brand-muted dark:bg-transparent rounded-full p-3">
          <img src="/logo.svg" alt="Plombery logo" />
        </div>

        <Title className="mb-2 text-center">Welcome to Plombery</Title>
        <Text className="text-center mb-8 text-gray-500 dark:text-gray-400">
          Enterprise workflow platform
        </Text>

        <TabGroup>
          <TabList className="mb-6">
            <Tab>Sign In</Tab>
            <Tab>Register</Tab>
          </TabList>
          
          <TabPanels>
            <TabPanel>
              <LoginForm />
            </TabPanel>
            <TabPanel>
              <RegisterForm />
            </TabPanel>
          </TabPanels>
        </TabGroup>

        <OAuthProviders />
      </Card>
    </div>
  )
}

export default LoginPage
